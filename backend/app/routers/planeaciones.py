import re
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from ..acceso import exigir_membresia
from ..audit import registrar
from ..db import get_db
from ..exportar import exportar_docx, exportar_pdf
from ..plantillas import PLANTILLA_PREDETERMINADA, PLANTILLAS, catalogo
from ..redaccion import documento_actual, generar, validar_edicion
from ..deps import get_current_user
from ..anexos import MAX_ANEXOS, materiales_anexos, resumen_anexo, secciones_anexos
from ..models import AnexoPlaneacion, ClaseMaterial, DocumentoPlaneacion, Group, Planeacion, User
from .grupos import _obtener_propio as _grupo_propio

router = APIRouter(prefix="/planeaciones", tags=["planeaciones"])

Estado = Literal["borrador", "terminada"]
ETAPAS = ("inicio", "desarrollo", "cierre")


class TextoEditar(BaseModel):
    titulo: str = Field(min_length=1, max_length=120)
    parrafos: list[str] = Field(default_factory=list, max_length=30)
    items: list[str] = Field(default_factory=list, max_length=60)
    pendientes: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("titulo")
    @classmethod
    def _titulo(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("El título no puede estar vacío")
        return v

    @field_validator("parrafos")
    @classmethod
    def _parrafos(cls, v: list[str]) -> list[str]:
        return [x.strip()[:2000] for x in v if x.strip()]

    @field_validator("items")
    @classmethod
    def _items(cls, v: list[str]) -> list[str]:
        return [x.strip()[:600] for x in v if x.strip()]

    @field_validator("pendientes")
    @classmethod
    def _pendientes(cls, v: list[str]) -> list[str]:
        return [x.strip()[:120] for x in v if x.strip()]


class EdicionDocumento(BaseModel):
    orden: list[str] = Field(max_length=20)
    textos: dict[str, TextoEditar]


def _limpiar_lista(valores: list[str], maximo_items: int = 30, maximo_largo: int = 300) -> list[str]:
    limpios = [v.strip() for v in valores if v and v.strip()]
    if len(limpios) > maximo_items:
        raise ValueError(f"No puede haber más de {maximo_items} elementos en esta lista")
    if any(len(v) > maximo_largo for v in limpios):
        raise ValueError(f"Cada elemento puede tener hasta {maximo_largo} caracteres")
    return limpios


class Actividades(BaseModel):
    inicio: list[str] = Field(default_factory=list)
    desarrollo: list[str] = Field(default_factory=list)
    cierre: list[str] = Field(default_factory=list)

    @field_validator("inicio", "desarrollo", "cierre")
    @classmethod
    def _listas(cls, v: list[str]) -> list[str]:
        return _limpiar_lista(v)


class PlaneacionEditar(BaseModel):
    """Campos de la planeación. La institución y el grupo se fijan al crear."""

    asignatura: str = Field(min_length=1, max_length=80)
    titulo: str = Field(min_length=1, max_length=160)
    temas: list[str] = Field(default_factory=list)
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    duracion_sesiones: int | None = Field(default=None, ge=1, le=60)
    proposito: str = Field(default="", max_length=4000)
    objetivos: str = Field(default="", max_length=4000)
    aprendizajes_esperados: list[str] = Field(default_factory=list)
    contenidos: list[str] = Field(default_factory=list)
    actividades: Actividades = Field(default_factory=Actividades)
    recursos: list[str] = Field(default_factory=list)
    estrategias: str = Field(default="", max_length=4000)
    criterios_evaluacion: str = Field(default="", max_length=4000)
    instrumentos: list[str] = Field(default_factory=list)
    observaciones: str = Field(default="", max_length=4000)
    adecuaciones: str = Field(default="", max_length=4000)
    estado: Estado = "borrador"

    @field_validator("temas", "aprendizajes_esperados", "contenidos", "recursos", "instrumentos")
    @classmethod
    def _listas(cls, v: list[str]) -> list[str]:
        return _limpiar_lista(v)

    @field_validator("asignatura", "titulo")
    @classmethod
    def _sin_espacios(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("No puede estar vacío")
        return v


class PlaneacionIn(PlaneacionEditar):
    group_id: int = Field(gt=0)


CAMPOS = [
    "asignatura", "titulo", "temas", "fecha_inicio", "fecha_fin", "duracion_sesiones",
    "proposito", "objetivos", "aprendizajes_esperados", "contenidos", "recursos",
    "estrategias", "criterios_evaluacion", "instrumentos", "observaciones", "adecuaciones", "estado",
]


def _validar_fechas(datos: PlaneacionEditar) -> None:
    if datos.fecha_inicio and datos.fecha_fin and datos.fecha_fin < datos.fecha_inicio:
        raise HTTPException(status_code=422, detail="La fecha de fin no puede ser anterior a la de inicio")


def _resumen(p: Planeacion) -> dict:
    return {
        "id": p.id,
        "titulo": p.titulo,
        "asignatura": p.asignatura,
        "estado": p.estado,
        "fecha_inicio": p.fecha_inicio.isoformat() if p.fecha_inicio else None,
        "fecha_fin": p.fecha_fin.isoformat() if p.fecha_fin else None,
        "group_id": p.group_id,
        "grupo_nombre": p.grupo.nombre,
        "institucion_id": p.institucion_id,
        "institucion_nombre": p.grupo.institucion.nombre,
        "actualizado_en": p.actualizado_en.isoformat() if p.actualizado_en else None,
    }


def _completo(p: Planeacion) -> dict:
    datos = {campo: getattr(p, campo) for campo in CAMPOS}
    datos["fecha_inicio"] = p.fecha_inicio.isoformat() if p.fecha_inicio else None
    datos["fecha_fin"] = p.fecha_fin.isoformat() if p.fecha_fin else None
    datos["actividades"] = {etapa: list((p.actividades or {}).get(etapa, [])) for etapa in ETAPAS}
    return {**_resumen(p), **datos}


def _obtener_propia(db: Session, usuario: User, planeacion_id: int) -> Planeacion:
    """Solo el docente dueño lee o modifica una planeación."""
    p = db.get(Planeacion, planeacion_id)
    if p is None or p.owner_id != usuario.id:
        raise HTTPException(status_code=404, detail="Planeación no encontrada")
    return p


def _aplicar(p: Planeacion, datos: PlaneacionEditar) -> None:
    valores = datos.model_dump()
    valores["actividades"] = {etapa: valores["actividades"][etapa] for etapa in ETAPAS}
    for campo, valor in valores.items():
        setattr(p, campo, valor)


@router.get("/plantillas")
def listar_plantillas(usuario: User = Depends(get_current_user)):
    return catalogo()


@router.get("")
def listar(
    grupo_id: int | None = None,
    asignatura: str | None = None,
    estado: Estado | None = None,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consulta = db.query(Planeacion).filter(Planeacion.owner_id == usuario.id)
    if grupo_id is not None:
        consulta = consulta.filter(Planeacion.group_id == grupo_id)
    if asignatura:
        consulta = consulta.filter(Planeacion.asignatura.ilike(f"%{asignatura.strip()}%"))
    if estado:
        consulta = consulta.filter(Planeacion.estado == estado)
    # Historial: lo más reciente primero.
    planeaciones = consulta.order_by(Planeacion.actualizado_en.desc(), Planeacion.id.desc()).all()
    return [_resumen(p) for p in planeaciones]


@router.get("/{planeacion_id}")
def detalle(planeacion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _completo(_obtener_propia(db, usuario, planeacion_id))


@router.post("", status_code=201)
def crear(body: PlaneacionIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo: Group = _grupo_propio(db, usuario, body.group_id)
    exigir_membresia(db, usuario, grupo.institucion_id)
    _validar_fechas(body)
    p = Planeacion(owner_id=usuario.id, group_id=grupo.id, institucion_id=grupo.institucion_id)
    _aplicar(p, body)
    db.add(p)
    db.commit()
    db.refresh(p)
    registrar(db, usuario.id, "planeacion.crear", f"id={p.id}")
    return _completo(p)


@router.put("/{planeacion_id}")
def actualizar(
    planeacion_id: int,
    body: PlaneacionEditar,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    _validar_fechas(body)
    _aplicar(p, body)
    db.commit()
    db.refresh(p)
    registrar(db, usuario.id, "planeacion.actualizar", f"id={p.id}")
    return _completo(p)


@router.post("/{planeacion_id}/duplicar", status_code=201)
def duplicar(planeacion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    origen = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, origen.institucion_id)
    copia = Planeacion(owner_id=usuario.id, group_id=origen.group_id, institucion_id=origen.institucion_id)
    for campo in CAMPOS:
        setattr(copia, campo, getattr(origen, campo))
    copia.titulo = f"{origen.titulo} (copia)"[:160]
    copia.estado = "borrador"
    copia.actividades = {etapa: list((origen.actividades or {}).get(etapa, [])) for etapa in ETAPAS}
    db.add(copia)
    db.commit()
    db.refresh(copia)
    registrar(db, usuario.id, "planeacion.duplicar", f"id={copia.id}")
    return _completo(copia)


@router.delete("/{planeacion_id}", status_code=204)
def eliminar(planeacion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    titulo = p.titulo
    db.query(DocumentoPlaneacion).filter(DocumentoPlaneacion.planeacion_id == p.id).delete()
    db.query(AnexoPlaneacion).filter(AnexoPlaneacion.planeacion_id == p.id).delete()
    db.delete(p)
    db.commit()
    registrar(db, usuario.id, "planeacion.eliminar", f"id={planeacion_id}")
    return Response(status_code=204)


def _guardado(db: Session, p: Planeacion) -> dict | None:
    fila = db.query(DocumentoPlaneacion).filter(DocumentoPlaneacion.planeacion_id == p.id).first()
    return {"orden": fila.orden, "textos": fila.textos} if fila else None


@router.get("/{planeacion_id}/documento-editado")
def leer_documento_editado(
    planeacion_id: int,
    modo: str = Query(default="manual", max_length=10),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Documento con los cambios del docente. Si nunca se editó, muestra el texto generado."""
    if modo not in ("manual", "ia"):
        raise HTTPException(status_code=422, detail="El modo debe ser manual o ia.")
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    documento = documento_actual(p, usuario.username, modo, _guardado(db, p), usuario)
    return {**documento, "secciones": _con_anexos(db, p, documento)}


@router.put("/{planeacion_id}/documento-editado")
def guardar_documento_editado(
    planeacion_id: int,
    body: EdicionDocumento,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    textos = {clave: texto.model_dump() for clave, texto in body.textos.items()}
    try:
        validar_edicion(body.orden, textos, p, usuario.username)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    fila = db.query(DocumentoPlaneacion).filter(DocumentoPlaneacion.planeacion_id == p.id).first()
    if fila is None:
        fila = DocumentoPlaneacion(planeacion_id=p.id)
        db.add(fila)
    fila.orden = list(body.orden)
    fila.textos = textos
    db.commit()
    registrar(db, usuario.id, "planeacion.documento_editar", f"id={p.id}")
    documento = documento_actual(p, usuario.username, "manual", _guardado(db, p), usuario)
    return {**documento, "secciones": _con_anexos(db, p, documento)}


@router.delete("/{planeacion_id}/documento-editado", status_code=204)
def regenerar_documento(
    planeacion_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Descarta los cambios del docente y vuelve al texto generado."""
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    db.query(DocumentoPlaneacion).filter(DocumentoPlaneacion.planeacion_id == p.id).delete()
    db.commit()
    registrar(db, usuario.id, "planeacion.documento_regenerar", f"id={p.id}")
    return Response(status_code=204)


def _con_anexos(db: Session, p: Planeacion, documento: dict) -> list[dict]:
    """Secciones del documento seguidas de los anexos, si la planeación tiene."""
    return documento["secciones"] + secciones_anexos(db, p)


class AnexosEditar(BaseModel):
    material_ids: list[int] = Field(default_factory=list, max_length=MAX_ANEXOS)


@router.get("/{planeacion_id}/anexos")
def leer_anexos(planeacion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    return [resumen_anexo(m) for m in materiales_anexos(db, p)]


@router.put("/{planeacion_id}/anexos")
def guardar_anexos(
    planeacion_id: int,
    body: AnexosEditar,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reemplaza la lista de anexos. Solo acepta materiales del mismo docente."""
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    ids = list(dict.fromkeys(body.material_ids))
    if len(ids) != len(body.material_ids):
        raise HTTPException(status_code=422, detail="Hay materiales repetidos en la lista.")
    materiales = {
        m.id: m
        for m in db.query(ClaseMaterial).filter(ClaseMaterial.id.in_(ids), ClaseMaterial.owner_id == usuario.id).all()
    } if ids else {}
    if len(materiales) != len(ids):
        raise HTTPException(status_code=422, detail="Uno de los materiales no existe o no es suyo.")
    db.query(AnexoPlaneacion).filter(AnexoPlaneacion.planeacion_id == p.id).delete()
    for orden, material_id in enumerate(ids, start=1):
        db.add(AnexoPlaneacion(planeacion_id=p.id, material_id=material_id, orden=orden))
    db.commit()
    registrar(db, usuario.id, "planeacion.anexos", f"id={p.id}")
    return [resumen_anexo(m) for m in materiales_anexos(db, p)]



@router.get("/{planeacion_id}/documento")
def documento(
    planeacion_id: int,
    modo: str = Query(default="manual", max_length=10),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Documento redactado y estructurado. El modo manual solo usa lo escrito por el docente."""
    if modo not in ("manual", "ia"):
        raise HTTPException(status_code=422, detail="El modo debe ser manual o ia.")
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    documento = generar(p, usuario.username, modo, usuario)
    return {**documento, "secciones": _con_anexos(db, p, documento)}


@router.get("/{planeacion_id}/exportar")
def exportar(
    planeacion_id: int,
    formato: Literal["docx", "pdf"] = Query(),
    plantilla: str = Query(default=PLANTILLA_PREDETERMINADA, max_length=40),
    modo: str = Query(default="manual", max_length=10),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if plantilla not in PLANTILLAS:
        raise HTTPException(status_code=422, detail="La plantilla no existe.")
    if modo not in ("manual", "ia"):
        raise HTTPException(status_code=422, detail="El modo debe ser manual o ia.")
    p = _obtener_propia(db, usuario, planeacion_id)
    exigir_membresia(db, usuario, p.institucion_id)
    guardado = _guardado(db, p)
    extra = secciones_anexos(db, p)
    if formato == "docx":
        contenido = exportar_docx(p, usuario.username, plantilla, modo, guardado, extra, usuario)
        tipo = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        contenido = exportar_pdf(p, usuario.username, plantilla, modo, guardado, extra, usuario)
        tipo = "application/pdf"
    base = re.sub(r"[^A-Za-z0-9_-]+", "-", f"Planeacion-{p.titulo}").strip("-")[:80] or "Planeacion"
    registrar(db, usuario.id, "planeacion.exportar", f"{formato}:id={p.id}")
    return Response(
        content=contenido,
        media_type=tipo,
        headers={"Content-Disposition": f'attachment; filename="{base}.{formato}"'},
    )

