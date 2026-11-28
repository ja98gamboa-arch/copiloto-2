import json
import re
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..acceso import exigir_membresia
from ..ai.planeacion_ia import AGREGAR_TEXTO, SISTEMA_PLANEACION, Accion, interpretar
from ..ai.provider import IAError, SinProveedor, obtener_proveedor
from ..audit import registrar
from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..lectura import EXTENSIONES_ESCANEADAS, TAMANO_ESCANEO, LecturaError, docx_desde_lineas, extraer_lineas
from ..formatos import (
    CAMPOS_PLANEACION,
    TAMANO_MAXIMO,
    detectar_campos,
    llenar,
    valores_de_planeacion,
    validar_archivo,
)
from ..models import Formato, Planeacion, User

router = APIRouter(prefix="/formatos", tags=["formatos"])

MENSAJE_SIN_IA = "La IA no está configurada. Puede escribir el contenido a mano."


class CampoEditar(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    campo_planeacion: str | None = None
    etiqueta: str | None = Field(default=None, min_length=1, max_length=60)
    eliminar: bool = False


class FormatoEditar(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    campos: list[CampoEditar] = Field(default_factory=list)


class GenerarIn(BaseModel):
    planeacion_id: int = Field(gt=0)
    valores: dict[str, str] = Field(default_factory=dict)


class SugerirIn(BaseModel):
    planeacion_id: int = Field(gt=0)
    campo_id: str = Field(min_length=1, max_length=20)


def _ruta(archivo: str):
    return get_settings().data_dir / "formatos" / archivo


def _obtener_propio(db: Session, usuario: User, formato_id: int) -> Formato:
    formato = db.get(Formato, formato_id)
    if formato is None or formato.owner_id != usuario.id:
        raise HTTPException(status_code=404, detail="Formato no encontrado")
    return formato


def _planeacion_propia(db: Session, usuario: User, planeacion_id: int) -> Planeacion:
    p = db.get(Planeacion, planeacion_id)
    if p is None or p.owner_id != usuario.id:
        raise HTTPException(status_code=404, detail="Planeación no encontrada")
    exigir_membresia(db, usuario, p.institucion_id)
    return p


def _resumen(f: Formato) -> dict:
    return {
        "id": f.id,
        "nombre": f.nombre,
        "tipo": f.tipo,
        "numero_campos": len(f.campos or []),
        "actualizado_en": f.actualizado_en.isoformat() if f.actualizado_en else None,
    }


def _detalle(f: Formato) -> dict:
    return {
        **_resumen(f),
        "campos": [
            {"id": c["id"], "etiqueta": c["etiqueta"], "campo_planeacion": c.get("campo_planeacion")}
            for c in f.campos or []
        ],
        "campos_planeacion": [{"clave": k, "nombre": v} for k, v in CAMPOS_PLANEACION.items()],
    }


@router.get("")
def listar(usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    formatos = db.query(Formato).filter(Formato.owner_id == usuario.id).order_by(Formato.nombre).all()
    return [_resumen(f) for f in formatos]


MAX_LINEAS_OCR = 400
MAX_CARACTERES_LINEA_OCR = 300


def _lineas_del_navegador(texto: str) -> list[str]:
    """Valida las líneas que el navegador leyó con OCR antes de convertirlas en Word."""
    try:
        lista = json.loads(texto)
    except ValueError:
        raise HTTPException(status_code=422, detail="El texto leído por OCR no es válido.")
    if not isinstance(lista, list) or len(lista) > MAX_LINEAS_OCR or not all(isinstance(linea, str) for linea in lista):
        raise HTTPException(status_code=422, detail="El texto leído por OCR no es válido.")
    limpias = [linea.strip()[:MAX_CARACTERES_LINEA_OCR] for linea in lista]
    limpias = [linea for linea in limpias if linea]
    if not limpias:
        raise HTTPException(status_code=422, detail="El OCR no encontró texto en el archivo.")
    return limpias


@router.post("", status_code=201)
async def subir(
    nombre: str = Form(min_length=1, max_length=120),
    archivo: UploadFile = File(...),
    lineas_ocr: str = Form(default=""),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    nombre_archivo = archivo.filename or ""
    extension = nombre_archivo.lower().rsplit(".", 1)[-1] if "." in nombre_archivo else ""
    contenido = await archivo.read(TAMANO_ESCANEO + 1)
    origen = "original"
    if extension in EXTENSIONES_ESCANEADAS:
        if len(contenido) > TAMANO_ESCANEO:
            raise HTTPException(status_code=422, detail="El archivo es demasiado grande (máximo 15 MB)")
        if lineas_ocr:
            lineas, origen = _lineas_del_navegador(lineas_ocr), "ocr"
        else:
            try:
                lineas, origen = extraer_lineas(contenido, extension, usuario)
            except LecturaError as exc:
                raise HTTPException(
                    status_code=422,
                    detail=f"{exc} Puede subirlo en Word o Excel, o pedir a su administrador que active el OCR.",
                )
        contenido = docx_desde_lineas(lineas)
        tipo = "docx"
    else:
        if len(contenido) > TAMANO_MAXIMO:
            raise HTTPException(status_code=422, detail="El archivo es demasiado grande (máximo 5 MB)")
        try:
            tipo = validar_archivo(nombre_archivo, contenido)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
    try:
        campos = detectar_campos(contenido, tipo)
    except Exception:
        raise HTTPException(status_code=422, detail="No se pudo leer el documento. Verifique que no esté dañado.")
    if not campos:
        raise HTTPException(
            status_code=422,
            detail="No encontramos campos. Escriba la etiqueta seguida de dos puntos, por ejemplo 'Asignatura:', con espacio para llenarlo.",
        )

    archivo_interno = f"{secrets.token_hex(16)}.{tipo}"
    carpeta = get_settings().data_dir / "formatos"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / archivo_interno).write_bytes(contenido)

    formato = Formato(
        owner_id=usuario.id,
        nombre=nombre.strip(),
        tipo=tipo,
        archivo=archivo_interno,
        campos=[{**c} for c in campos],
    )
    db.add(formato)
    db.commit()
    db.refresh(formato)
    registrar(db, usuario.id, "formato.subir", f"id={formato.id}")
    return {**_detalle(formato), "origen": origen}


@router.get("/{formato_id}")
def detalle(formato_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _detalle(_obtener_propio(db, usuario, formato_id))


@router.put("/{formato_id}")
def actualizar(
    formato_id: int,
    body: FormatoEditar,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    formato = _obtener_propio(db, usuario, formato_id)
    editados = {c.id: c for c in body.campos}
    for c in body.campos:
        if c.campo_planeacion is not None and c.campo_planeacion not in CAMPOS_PLANEACION:
            raise HTTPException(status_code=422, detail="Campo de planeación no válido")
    nuevos = []
    for campo in formato.campos or []:
        cambio = editados.get(campo["id"])
        if cambio and cambio.eliminar:
            continue  # el campo deja de llenarse; el texto del formato no se toca
        nuevo = dict(campo)
        if cambio:
            nuevo["campo_planeacion"] = cambio.campo_planeacion
            if cambio.etiqueta:
                nuevo["etiqueta"] = cambio.etiqueta.strip().rstrip(":").strip()
        nuevos.append(nuevo)
    formato.nombre = body.nombre.strip()
    formato.campos = nuevos  # se reasigna la lista para que SQLAlchemy registre el cambio
    db.commit()
    db.refresh(formato)
    return _detalle(formato)


@router.delete("/{formato_id}", status_code=204)
def eliminar(formato_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    formato = _obtener_propio(db, usuario, formato_id)
    nombre = formato.nombre
    ruta = _ruta(formato.archivo)
    db.delete(formato)
    db.commit()
    if ruta.exists():
        ruta.unlink()
    registrar(db, usuario.id, "formato.eliminar", f"id={formato_id}")
    return Response(status_code=204)


def _valores_base(formato: Formato, planeacion: Planeacion, usuario: User) -> dict[str, str]:
    """Valor sugerido por campo: lo que dice la planeación según el mapeo del formato."""
    datos = valores_de_planeacion(planeacion, usuario.username)
    return {
        c["id"]: datos.get(c.get("campo_planeacion"), "") if c.get("campo_planeacion") else ""
        for c in formato.campos or []
    }


@router.get("/{formato_id}/vista-previa")
def vista_previa(
    formato_id: int,
    planeacion_id: int = Query(gt=0),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    formato = _obtener_propio(db, usuario, formato_id)
    planeacion = _planeacion_propia(db, usuario, planeacion_id)
    valores = _valores_base(formato, planeacion, usuario)
    return {
        "campos": [
            {
                "id": c["id"],
                "etiqueta": c["etiqueta"],
                "campo_planeacion": c.get("campo_planeacion"),
                "valor": valores[c["id"]],
            }
            for c in formato.campos or []
        ],
        "planeacion": {"id": planeacion.id, "titulo": planeacion.titulo},
    }


def _nombre_descarga(formato: Formato, planeacion: Planeacion) -> str:
    base = f"{formato.nombre}-{planeacion.titulo}"
    limpio = re.sub(r"[^A-Za-z0-9_-]+", "-", base).strip("-")[:80] or "planeacion"
    return f"{limpio}.{formato.tipo}"


@router.post("/{formato_id}/generar")
def generar(
    formato_id: int,
    body: GenerarIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    formato = _obtener_propio(db, usuario, formato_id)
    planeacion = _planeacion_propia(db, usuario, body.planeacion_id)
    ruta = _ruta(formato.archivo)
    if not ruta.exists():
        raise HTTPException(status_code=404, detail="El archivo de este formato ya no existe. Súbalo de nuevo.")
    base = _valores_base(formato, planeacion, usuario)
    finales = {cid: body.valores.get(cid, valor) for cid, valor in base.items()}
    contenido = llenar(ruta.read_bytes(), formato.tipo, formato.campos or [], finales)
    registrar(db, usuario.id, "formato.generar", f"id={formato.id}")
    tipos = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    return Response(
        content=contenido,
        media_type=tipos[formato.tipo],
        headers={"Content-Disposition": f'attachment; filename="{_nombre_descarga(formato, planeacion)}"'},
    )


@router.post("/{formato_id}/sugerir")
def sugerir(
    formato_id: int,
    body: SugerirIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Propone contenido para un campo del formato. No guarda nada: el docente decide."""
    formato = _obtener_propio(db, usuario, formato_id)
    planeacion = _planeacion_propia(db, usuario, body.planeacion_id)
    campo = next((c for c in formato.campos or [] if c["id"] == body.campo_id), None)
    if campo is None:
        raise HTTPException(status_code=404, detail="Campo no encontrado en este formato")

    proveedor = obtener_proveedor(usuario)
    if isinstance(proveedor, SinProveedor):
        return {"estado": "ia_no_configurada", "sugerencias": [], "mensaje": MENSAJE_SIN_IA}

    datos = valores_de_planeacion(planeacion, usuario.username)
    contexto = [
        f"Nivel educativo: {planeacion.grupo.nivel}",
        f"Grupo: {planeacion.grupo.nombre}",
        f"Institución: {planeacion.grupo.institucion.nombre}",
        f"Asignatura: {datos['asignatura'] or 'no especificada'}",
        f"Título de la planeación: {datos['titulo'] or 'sin título'}",
        f"Temas: {datos['temas'] or 'no especificados'}",
        f"Sección del formato: {campo['etiqueta']}",
        "Tarea: redacta el contenido de esta sección de la planeación, en 1 a 3 oraciones o viñetas, "
        "sin inventar datos de la institución ni de alumnos.",
        "Responde solo con un arreglo JSON de cadenas en español, sin texto adicional. Máximo 3 elementos.",
    ]
    accion = Accion("sugerir_campo_formato", "Sugerir", AGREGAR_TEXTO, False, "")
    try:
        texto = proveedor.responder("\n".join(contexto), sistema=SISTEMA_PLANEACION, max_tokens=600)
    except IAError:
        registrar(db, usuario.id, "ia.error", proveedor.nombre)
        raise HTTPException(status_code=503, detail="El servicio de IA no respondió. Intente de nuevo en unos minutos.")
    sugerencias = interpretar(texto, accion)
    registrar(db, usuario.id, "ia.formato", f"campo:{campo['id']}")
    return {
        "estado": "ok" if sugerencias else "sin_resultado",
        "sugerencias": sugerencias,
        "mensaje": None if sugerencias else "La IA no propuso sugerencias utilizables. Intente de nuevo.",
    }
