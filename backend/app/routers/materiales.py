import secrets

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy.orm import Session

from ..acceso import exigir_membresia
from ..ai.provider import IAError
from ..audit import registrar
from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..materiales import EXTENSIONES, TAMANO_MAXIMO, MaterialError, extraer_texto, proponer, recortar
from ..models import AnexoPlaneacion, ClaseMaterial, Group, User

router = APIRouter(prefix="/materiales", tags=["materiales"])

MENSAJE_SIN_IA = "La IA no está configurada. Puede escribir temas y contenidos a mano."


def _grupo_propio(db: Session, usuario: User, group_id: int) -> Group:
    grupo = db.get(Group, group_id)
    if grupo is None or grupo.owner_id != usuario.id:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    exigir_membresia(db, usuario, grupo.institucion_id)
    return grupo


def _obtener_propio(db: Session, usuario: User, material_id: int) -> ClaseMaterial:
    material = db.get(ClaseMaterial, material_id)
    if material is None or material.owner_id != usuario.id:
        raise HTTPException(status_code=404, detail="Material no encontrado")
    exigir_membresia(db, usuario, material.institucion_id)
    return material


def _resumen(m: ClaseMaterial) -> dict:
    return {
        "id": m.id,
        "group_id": m.group_id,
        "asignatura": m.asignatura,
        "nombre": m.nombre,
        "tipo": m.tipo,
        "tamano": m.tamano,
        "caracteres": m.caracteres,
        "truncado": m.truncado,
        "creado_en": m.creado_en.isoformat() if m.creado_en else None,
    }


@router.post("", status_code=201)
async def subir(
    group_id: int = Form(gt=0),
    asignatura: str = Form(min_length=1, max_length=80),
    nombre: str = Form(default="", max_length=120),
    archivo: UploadFile = File(...),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grupo = _grupo_propio(db, usuario, group_id)
    nombre_archivo = archivo.filename or ""
    extension = nombre_archivo.lower().rsplit(".", 1)[-1] if "." in nombre_archivo else ""
    if extension not in EXTENSIONES:
        raise HTTPException(status_code=422, detail="Solo se aceptan archivos PDF, Word (.docx) o TXT.")
    contenido = await archivo.read(TAMANO_MAXIMO + 1)
    if len(contenido) > TAMANO_MAXIMO:
        raise HTTPException(status_code=422, detail="El archivo es demasiado grande (máximo 10 MB).")
    if not contenido:
        raise HTTPException(status_code=422, detail="El archivo está vacío.")
    try:
        texto, truncado = recortar(extraer_texto(contenido, extension, nombre_archivo))
    except MaterialError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    archivo_interno = f"{secrets.token_hex(16)}.{extension}"
    carpeta = get_settings().data_dir / "materiales"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / archivo_interno).write_bytes(contenido)

    material = ClaseMaterial(
        owner_id=usuario.id,
        institucion_id=grupo.institucion_id,
        group_id=grupo.id,
        asignatura=asignatura.strip(),
        nombre=(nombre.strip() or nombre_archivo)[:120],
        tipo=extension,
        archivo=archivo_interno,
        texto=texto,
        caracteres=len(texto),
        truncado=truncado,
        tamano=len(contenido),
    )
    db.add(material)
    db.commit()
    db.refresh(material)
    registrar(db, usuario.id, "material.subir", f"id={material.id}")
    return _resumen(material)


@router.get("")
def listar(
    group_id: int | None = Query(default=None, gt=0),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consulta = db.query(ClaseMaterial).filter(ClaseMaterial.owner_id == usuario.id)
    if group_id is not None:
        consulta = consulta.filter(ClaseMaterial.group_id == group_id)
    return [_resumen(m) for m in consulta.order_by(ClaseMaterial.asignatura, ClaseMaterial.nombre).all()]


MAX_RESULTADOS_BUSQUEDA = 50
MAX_FRAGMENTOS_POR_MATERIAL = 3
CONTEXTO_BUSQUEDA = 70


@router.get("/buscar")
def buscar(
    q: str = Query(min_length=2, max_length=120),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca un texto dentro de los materiales del usuario y devuelve fragmentos con contexto."""
    termino = q.strip().lower()
    if len(termino) < 2:
        raise HTTPException(status_code=422, detail="Escriba al menos 2 caracteres para buscar.")
    materiales = (
        db.query(ClaseMaterial)
        .filter(ClaseMaterial.owner_id == usuario.id)
        .order_by(ClaseMaterial.asignatura, ClaseMaterial.nombre)
        .all()
    )
    resultados = []
    for m in materiales:
        texto = m.texto or ""
        minusculas = texto.lower()
        fragmentos = []
        inicio = 0
        while len(fragmentos) < MAX_FRAGMENTOS_POR_MATERIAL:
            posicion = minusculas.find(termino, inicio)
            if posicion < 0:
                break
            desde = max(0, posicion - CONTEXTO_BUSQUEDA)
            hasta = min(len(texto), posicion + len(termino) + CONTEXTO_BUSQUEDA)
            fragmento = " ".join(texto[desde:hasta].split())
            fragmentos.append(("…" if desde > 0 else "") + fragmento + ("…" if hasta < len(texto) else ""))
            inicio = posicion + len(termino)
        if fragmentos:
            resultados.append({**_resumen(m), "fragmentos": fragmentos})
            if len(resultados) >= MAX_RESULTADOS_BUSQUEDA:
                break
    return resultados


@router.get("/{material_id}")
def detalle(material_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = _obtener_propio(db, usuario, material_id)
    return {**_resumen(m), "texto": m.texto}


@router.delete("/{material_id}", status_code=204)
def eliminar(material_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = _obtener_propio(db, usuario, material_id)
    ruta = get_settings().data_dir / "materiales" / m.archivo
    nombre = m.nombre
    db.query(AnexoPlaneacion).filter(AnexoPlaneacion.material_id == m.id).delete()
    db.delete(m)
    db.commit()
    ruta.unlink(missing_ok=True)
    registrar(db, usuario.id, "material.eliminar", f"id={material_id}")
    return Response(status_code=204)


@router.post("/{material_id}/propuesta")
def propuesta(material_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Temas y contenidos sugeridos por la IA. No se guardan: el docente decide qué usa."""
    m = _obtener_propio(db, usuario, material_id)
    grupo = db.get(Group, m.group_id)
    try:
        resultado = proponer(m.texto, m.asignatura, grupo.nivel if grupo else "", usuario)
    except IAError as exc:
        if str(exc) == "La IA no está configurada":
            raise HTTPException(status_code=503, detail=MENSAJE_SIN_IA)
        raise HTTPException(status_code=503, detail="La IA no pudo generar la propuesta. Intente de nuevo.")
    registrar(db, usuario.id, "material.propuesta", f"id={m.id}")
    return {
        **resultado,
        "aviso": "Revise las propuestas antes de usarlas. La app no las guardó.",
    }