from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import registrar
from ..db import get_db
from ..deps import get_current_user
from ..models import Actividad, Alumno, Calificacion, Evaluacion, User
from .alumnos import _alumno_propio, _a_dict as _alumno_a_dict
from .grupos import _obtener_propio

router = APIRouter(tags=["academico"])

TipoActividad = Literal["tarea", "proyecto", "participacion", "otra"]


class ActividadIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    tipo: TipoActividad = "tarea"
    fecha_limite: date | None = None
    puntuacion_maxima: float = Field(default=10, gt=0, le=100)


class EvaluacionIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    fecha: date | None = None
    puntuacion_maxima: float = Field(default=10, gt=0, le=100)


class CalificacionIn(BaseModel):
    alumno_id: int
    tipo: Literal["actividad", "evaluacion"]
    item_id: int
    valor: float | None = Field(default=None, ge=0)
    observacion: str = Field(default="", max_length=300)


def _actividad_dict(a: Actividad) -> dict:
    return {
        "id": a.id,
        "nombre": a.nombre,
        "tipo": a.tipo,
        "fecha_limite": a.fecha_limite.isoformat() if a.fecha_limite else None,
        "puntuacion_maxima": a.puntuacion_maxima,
    }


def _evaluacion_dict(e: Evaluacion) -> dict:
    return {
        "id": e.id,
        "nombre": e.nombre,
        "fecha": e.fecha.isoformat() if e.fecha else None,
        "puntuacion_maxima": e.puntuacion_maxima,
    }


def _redondear(numero: float) -> float:
    """Redondeo comercial a un decimal (8.25 -> 8.3), no el redondeo al par de Python."""
    return float(Decimal(str(numero)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _sobre_diez(valor: float, maxima: float) -> float:
    return _redondear(valor / maxima * 10)


def _promedio(valores: list[float]) -> float | None:
    return _redondear(sum(valores) / len(valores)) if valores else None


def _item_propio(db: Session, usuario: User, tipo: str, item_id: int):
    modelo = Actividad if tipo == "actividad" else Evaluacion
    item = db.get(modelo, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Actividad o evaluación no encontrada")
    _obtener_propio(db, usuario, item.group_id)  # 404 si el grupo no es del docente
    return item


# ----- Actividades -----

@router.get("/grupos/{grupo_id}/actividades")
def listar_actividades(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    actividades = sorted(grupo.actividades, key=lambda a: (a.fecha_limite is None, a.fecha_limite, a.nombre))
    return [_actividad_dict(a) for a in actividades]


@router.post("/grupos/{grupo_id}/actividades", status_code=201)
def crear_actividad(grupo_id: int, body: ActividadIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    actividad = Actividad(group_id=grupo.id, **body.model_dump())
    db.add(actividad)
    db.commit()
    db.refresh(actividad)
    registrar(db, usuario.id, "actividad.crear", f"grupo={grupo.id}")
    return _actividad_dict(actividad)


@router.put("/actividades/{actividad_id}")
def actualizar_actividad(actividad_id: int, body: ActividadIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    actividad = _item_propio(db, usuario, "actividad", actividad_id)
    for campo, valor in body.model_dump().items():
        setattr(actividad, campo, valor)
    db.commit()
    db.refresh(actividad)
    registrar(db, usuario.id, "actividad.actualizar", f"id={actividad.id}")
    return _actividad_dict(actividad)


@router.delete("/actividades/{actividad_id}", status_code=204)
def eliminar_actividad(actividad_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    actividad = _item_propio(db, usuario, "actividad", actividad_id)
    db.delete(actividad)  # borra también sus calificaciones (cascada del ORM)
    db.commit()
    registrar(db, usuario.id, "actividad.eliminar", f"id={actividad_id}")
    return Response(status_code=204)


# ----- Evaluaciones -----

@router.get("/grupos/{grupo_id}/evaluaciones")
def listar_evaluaciones(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    evaluaciones = sorted(grupo.evaluaciones, key=lambda e: (e.fecha is None, e.fecha, e.nombre))
    return [_evaluacion_dict(e) for e in evaluaciones]


@router.post("/grupos/{grupo_id}/evaluaciones", status_code=201)
def crear_evaluacion(grupo_id: int, body: EvaluacionIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    evaluacion = Evaluacion(group_id=grupo.id, **body.model_dump())
    db.add(evaluacion)
    db.commit()
    db.refresh(evaluacion)
    registrar(db, usuario.id, "evaluacion.crear", f"grupo={grupo.id}")
    return _evaluacion_dict(evaluacion)


@router.put("/evaluaciones/{evaluacion_id}")
def actualizar_evaluacion(evaluacion_id: int, body: EvaluacionIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    evaluacion = _item_propio(db, usuario, "evaluacion", evaluacion_id)
    for campo, valor in body.model_dump().items():
        setattr(evaluacion, campo, valor)
    db.commit()
    db.refresh(evaluacion)
    registrar(db, usuario.id, "evaluacion.actualizar", f"id={evaluacion.id}")
    return _evaluacion_dict(evaluacion)


@router.delete("/evaluaciones/{evaluacion_id}", status_code=204)
def eliminar_evaluacion(evaluacion_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    evaluacion = _item_propio(db, usuario, "evaluacion", evaluacion_id)
    db.delete(evaluacion)  # borra también sus calificaciones (cascada del ORM)
    db.commit()
    registrar(db, usuario.id, "evaluacion.eliminar", f"id={evaluacion_id}")
    return Response(status_code=204)


# ----- Calificaciones -----

@router.get("/grupos/{grupo_id}/calificaciones")
def matriz_calificaciones(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Tabla completa del grupo: alumnos en filas, actividades y evaluaciones en columnas."""
    grupo = _obtener_propio(db, usuario, grupo_id)
    actividades = sorted(grupo.actividades, key=lambda a: (a.fecha_limite is None, a.fecha_limite, a.nombre))
    evaluaciones = sorted(grupo.evaluaciones, key=lambda e: (e.fecha is None, e.fecha, e.nombre))
    alumnos = sorted(grupo.alumnos, key=lambda a: (a.apellidos.lower(), a.nombre.lower()))

    filas = []
    for alumno in alumnos:
        celdas = {}
        sobre_diez = []
        for c in alumno.calificaciones:
            if c.actividad_id is not None:
                clave, maxima = f"actividad-{c.actividad_id}", c.actividad.puntuacion_maxima
            else:
                clave, maxima = f"evaluacion-{c.evaluacion_id}", c.evaluacion.puntuacion_maxima
            celdas[clave] = {"valor": c.valor, "observacion": c.observacion}
            sobre_diez.append(_sobre_diez(c.valor, maxima))
        filas.append({
            "alumno": _alumno_a_dict(alumno),
            "celdas": celdas,
            "promedio": _promedio(sobre_diez),
        })

    return {
        "actividades": [_actividad_dict(a) for a in actividades],
        "evaluaciones": [_evaluacion_dict(e) for e in evaluaciones],
        "alumnos": filas,
    }


@router.put("/calificaciones")
def guardar_calificacion(body: CalificacionIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Guarda o borra (valor vacío) una calificación. Solo la captura el docente."""
    alumno = db.get(Alumno, body.alumno_id)
    if alumno is None:
        raise HTTPException(status_code=404, detail="Alumno no encontrado")
    _obtener_propio(db, usuario, alumno.group_id)
    item = _item_propio(db, usuario, body.tipo, body.item_id)

    if item.group_id != alumno.group_id:
        raise HTTPException(status_code=422, detail="El alumno y la actividad o evaluación no pertenecen al mismo grupo.")

    filtro = (
        Calificacion.alumno_id == alumno.id,
        Calificacion.actividad_id == item.id if body.tipo == "actividad" else Calificacion.evaluacion_id == item.id,
    )
    existente = db.query(Calificacion).filter(*filtro).first()

    if body.valor is None:
        if existente is not None:
            db.delete(existente)
            db.commit()
        return {"valor": None, "observacion": ""}

    if body.valor > item.puntuacion_maxima:
        raise HTTPException(
            status_code=422,
            detail=f"La calificación no puede ser mayor a {item.puntuacion_maxima:g}.",
        )

    if existente is None:
        existente = Calificacion(alumno_id=alumno.id, valor=body.valor, observacion=body.observacion)
        if body.tipo == "actividad":
            existente.actividad_id = item.id
        else:
            existente.evaluacion_id = item.id
        db.add(existente)
    else:
        existente.valor = body.valor
        existente.observacion = body.observacion
    db.commit()
    registrar(db, usuario.id, "calificacion.guardar", f"alumno={alumno.id} {body.tipo}={item.id}")
    return {"valor": existente.valor, "observacion": existente.observacion}


# ----- Historial por alumno -----

@router.get("/alumnos/{alumno_id}/historial")
def historial_alumno(alumno_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alumno = _alumno_propio(db, usuario, alumno_id)
    registros = []
    for c in alumno.calificaciones:
        if c.actividad_id is not None:
            evento, tipo, fecha, maxima = c.actividad, "actividad", c.actividad.fecha_limite, c.actividad.puntuacion_maxima
        else:
            evento, tipo, fecha, maxima = c.evaluacion, "evaluacion", c.evaluacion.fecha, c.evaluacion.puntuacion_maxima
        registros.append({
            "tipo": tipo,
            "evento": evento.nombre,
            "fecha": fecha.isoformat() if fecha else None,
            "valor": c.valor,
            "maxima": maxima,
            "sobre_diez": _sobre_diez(c.valor, maxima),
            "observacion": c.observacion,
        })
    registros.sort(key=lambda r: (r["fecha"] is None, r["fecha"] or "", r["evento"]))

    def promedio_de(tipo: str | None) -> float | None:
        return _promedio([r["sobre_diez"] for r in registros if tipo is None or r["tipo"] == tipo])

    return {
        "alumno": _alumno_a_dict(alumno),
        "calificaciones": registros,
        "promedio": promedio_de(None),
        "promedio_actividades": promedio_de("actividad"),
        "promedio_evaluaciones": promedio_de("evaluacion"),
    }
