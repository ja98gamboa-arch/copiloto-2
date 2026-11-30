from collections import Counter
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import registrar
from ..db import get_db
from ..deps import get_current_user
from ..models import ESTADOS_ASISTENCIA, Alumno, Group, RegistroAsistencia, SesionClase, User
from .grupos import _obtener_propio

router = APIRouter(tags=["asistencia"])

Estado = Literal["asistencia", "falta", "retardo", "justificante"]
ESTADO_POR_DEFECTO = "asistencia"


class SesionIn(BaseModel):
    fecha: date


class RegistroIn(BaseModel):
    alumno_id: int = Field(gt=0)
    estado: Estado


class RegistrosIn(BaseModel):
    registros: list[RegistroIn] = Field(max_length=200)


def _alumnos_activos(grupo: Group) -> list[Alumno]:
    return sorted(
        (a for a in grupo.alumnos if a.activo),
        key=lambda a: (a.apellidos.lower(), a.nombre.lower()),
    )


def _estados_guardados(sesion: SesionClase) -> dict[int, str]:
    return {r.alumno_id: r.estado for r in sesion.registros}


def _sesion_propia(db: Session, usuario: User, sesion_id: int) -> SesionClase:
    sesion = db.get(SesionClase, sesion_id)
    if sesion is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    _obtener_propio(db, usuario, sesion.group_id)  # lanza 404 si la sesión no es del docente
    return sesion


def _conteo(sesion: SesionClase) -> dict[str, int]:
    if sesion.suspendida:
        return {estado: 0 for estado in ESTADOS_ASISTENCIA}
    guardados = _estados_guardados(sesion)
    cuenta = Counter(
        guardados.get(a.id, ESTADO_POR_DEFECTO) for a in _alumnos_activos(sesion.grupo)
    )
    return {estado: cuenta.get(estado, 0) for estado in ESTADOS_ASISTENCIA}


def _resumen_sesion(sesion: SesionClase) -> dict:
    return {
        "id": sesion.id,
        "fecha": sesion.fecha.isoformat(),
        "grupo_id": sesion.group_id,
        "suspendida": sesion.suspendida,
        "conteo": _conteo(sesion),
    }


def _detalle_sesion(sesion: SesionClase) -> dict:
    guardados = _estados_guardados(sesion)
    registros = [] if sesion.suspendida else [
        {
            "alumno_id": a.id,
            "nombre": a.nombre,
            "apellidos": a.apellidos,
            "estado": guardados.get(a.id, ESTADO_POR_DEFECTO),
        }
        for a in _alumnos_activos(sesion.grupo)
    ]
    return {
        **_resumen_sesion(sesion),
        "grupo_nombre": sesion.grupo.nombre,
        "registros": registros,
    }


class SuspensionIn(BaseModel):
    suspendida: bool


@router.get("/grupos/{grupo_id}/sesiones")
def listar_sesiones(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    sesiones = sorted(grupo.sesiones, key=lambda s: s.fecha, reverse=True)
    return [_resumen_sesion(s) for s in sesiones]


@router.post("/grupos/{grupo_id}/sesiones")
def abrir_sesion(
    grupo_id: int,
    body: SesionIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Abre el pase de lista de esa fecha. Si ya existe, devuelve la misma sesión."""
    grupo = _obtener_propio(db, usuario, grupo_id)
    sesion = next((s for s in grupo.sesiones if s.fecha == body.fecha), None)
    if sesion is None:
        sesion = SesionClase(group_id=grupo.id, fecha=body.fecha)
        db.add(sesion)
        db.commit()
        db.refresh(sesion)
        registrar(db, usuario.id, "asistencia.sesion_crear", f"grupo={grupo.id}")
    return _detalle_sesion(sesion)


@router.get("/sesiones/{sesion_id}")
def detalle_sesion(sesion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sesion = _sesion_propia(db, usuario, sesion_id)
    return _detalle_sesion(sesion)


@router.put("/sesiones/{sesion_id}")
def guardar_asistencia(
    sesion_id: int,
    body: RegistrosIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sesion = _sesion_propia(db, usuario, sesion_id)
    if sesion.suspendida:
        raise HTTPException(status_code=422, detail="La clase está suspendida. Quite la suspensión para pasar lista.")
    activos = {a.id for a in _alumnos_activos(sesion.grupo)}
    pedidos = {r.alumno_id: r.estado for r in body.registros}
    if any(alumno_id not in activos for alumno_id in pedidos):
        raise HTTPException(
            status_code=422,
            detail="Hay alumnos que no pertenecen a este grupo o están inactivos",
        )

    existentes = {r.alumno_id: r for r in sesion.registros}
    for alumno_id, estado in pedidos.items():
        if alumno_id in existentes:
            existentes[alumno_id].estado = estado
        else:
            db.add(RegistroAsistencia(sesion_id=sesion.id, alumno_id=alumno_id, estado=estado))
    db.commit()
    db.refresh(sesion)
    registrar(db, usuario.id, "asistencia.guardar", f"sesion={sesion.id}")
    return _detalle_sesion(sesion)


@router.put("/sesiones/{sesion_id}/suspension")
def cambiar_suspension(
    sesion_id: int,
    body: SuspensionIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Marca o quita una clase suspendida (día perdido). Al suspenderla se borra el pase de lista."""
    sesion = _sesion_propia(db, usuario, sesion_id)
    sesion.suspendida = body.suspendida
    if body.suspendida:
        for registro in list(sesion.registros):
            db.delete(registro)
    db.commit()
    db.refresh(sesion)
    registrar(db, usuario.id, "asistencia.suspension", f"sesion={sesion.id} suspendida={body.suspendida}")
    return _detalle_sesion(sesion)


@router.delete("/sesiones/{sesion_id}", status_code=204)
def eliminar_sesion(sesion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sesion = _sesion_propia(db, usuario, sesion_id)
    sesion_eliminada = sesion.id
    db.delete(sesion)
    db.commit()
    registrar(db, usuario.id, "asistencia.sesion_eliminar", f"sesion={sesion_eliminada}")
    return Response(status_code=204)


@router.get("/grupos/{grupo_id}/asistencia/resumen")
def resumen_asistencia(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Cuántas veces tiene cada alumno activo cada estado, sumando todas las sesiones del grupo."""
    grupo = _obtener_propio(db, usuario, grupo_id)
    mapas = [_estados_guardados(s) for s in grupo.sesiones if not s.suspendida]
    filas = []
    for alumno in _alumnos_activos(grupo):
        cuenta = Counter(m.get(alumno.id, ESTADO_POR_DEFECTO) for m in mapas)
        filas.append(
            {
                "alumno_id": alumno.id,
                "nombre": alumno.nombre,
                "apellidos": alumno.apellidos,
                **{estado: cuenta.get(estado, 0) for estado in ESTADOS_ASISTENCIA},
            }
        )
    return {"sesiones": len(mapas), "alumnos": filas}
