from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import registrar
from ..db import get_db
from ..deps import get_current_user
from ..dosificacion import dosificar, fechas_de_clase
from ..models import Planeacion, User
from .grupos import _obtener_propio

router = APIRouter(tags=["dosificacion"])


class DiasClaseIn(BaseModel):
    dias: list[int] = Field(default_factory=list, max_length=7)


def _dosificar_planeacion(planeacion: Planeacion, dias: list[int], perdidas: set) -> dict:
    base = {"id": planeacion.id, "titulo": planeacion.titulo, "asignatura": planeacion.asignatura}
    if not dias:
        return {**base, "pendiente": "Defina los días de clase del grupo."}
    if not planeacion.fecha_inicio or not planeacion.fecha_fin:
        return {**base, "pendiente": "Defina la fecha de inicio y de fin en la planeación."}
    if not planeacion.temas:
        return {**base, "pendiente": "La planeación no tiene temas."}

    fechas = fechas_de_clase(planeacion.fecha_inicio, planeacion.fecha_fin, dias, perdidas)
    temas, faltan = dosificar(list(planeacion.temas), planeacion.duracion_sesiones, fechas)
    return {
        **base,
        "sesiones_disponibles": len(fechas),
        "sesiones_necesarias": sum(t.sesiones for t in temas),
        "faltan": faltan,
        "temas": [
            {
                "tema": t.tema,
                "sesiones": t.sesiones,
                "inicio": t.inicio.isoformat() if t.inicio else None,
                "fin": t.fin.isoformat() if t.fin else None,
                "fuera_de_periodo": t.fuera_de_periodo,
            }
            for t in temas
        ],
    }


@router.put("/grupos/{grupo_id}/dias-clase")
def guardar_dias_clase(
    grupo_id: int,
    body: DiasClaseIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grupo = _obtener_propio(db, usuario, grupo_id)
    if any(d < 0 or d > 6 for d in body.dias):
        raise HTTPException(status_code=422, detail="Los días deben ir del 0 (lunes) al 6 (domingo)")
    grupo.dias_clase = sorted(set(body.dias))
    db.commit()
    registrar(db, usuario.id, "grupo.dias_clase", f"grupo={grupo.id}")
    return {"dias_clase": grupo.dias_clase}


@router.get("/grupos/{grupo_id}/dosificacion")
def dosificacion_del_grupo(
    grupo_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reparte los temas de cada planeación del grupo en sus días de clase, sin contar los días perdidos."""
    grupo = _obtener_propio(db, usuario, grupo_id)
    dias = list(grupo.dias_clase or [])
    perdidas = {s.fecha for s in grupo.sesiones if s.suspendida}
    planeaciones = (
        db.query(Planeacion)
        .filter(Planeacion.group_id == grupo.id, Planeacion.owner_id == usuario.id)
        .order_by(Planeacion.titulo)
        .all()
    )
    return {
        "dias_clase": dias,
        "dias_perdidos": sorted(d.isoformat() for d in perdidas),
        "planeaciones": [_dosificar_planeacion(p, dias, perdidas) for p in planeaciones],
    }
