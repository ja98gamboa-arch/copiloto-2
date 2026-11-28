from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..acceso import exigir_membresia
from ..audit import registrar
from ..db import get_db
from ..deps import get_current_user
from ..models import Group, User

router = APIRouter(prefix="/grupos", tags=["grupos"])

Nivel = Literal["preescolar", "primaria", "secundaria", "preparatoria"]


class GrupoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=40)
    nivel: Nivel
    institucion_id: int = Field(gt=0)
    horario: str = Field(default="", max_length=120)
    recursos: str = Field(default="", max_length=1000)


class GrupoEditar(BaseModel):
    """Al editar no se cambia la institución: un grupo no se mueve entre escuelas."""

    nombre: str = Field(min_length=1, max_length=40)
    nivel: Nivel
    horario: str = Field(default="", max_length=120)
    recursos: str = Field(default="", max_length=1000)


def _a_dict(grupo: Group) -> dict:
    return {
        "id": grupo.id,
        "nombre": grupo.nombre,
        "nivel": grupo.nivel,
        "horario": grupo.horario,
        "numero_alumnos": grupo.numero_alumnos,
        "recursos": grupo.recursos,
        "institucion_id": grupo.institucion_id,
        "institucion_nombre": grupo.institucion.nombre,
    }


def _obtener_propio(db: Session, usuario: User, grupo_id: int) -> Group:
    """Cada docente solo ve y modifica sus propios grupos."""
    grupo = db.get(Group, grupo_id)
    if grupo is None or grupo.owner_id != usuario.id:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    return grupo


@router.get("")
def listar(usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupos = db.query(Group).filter(Group.owner_id == usuario.id).order_by(Group.nombre).all()
    return [_a_dict(g) for g in grupos]


def _resumen(grupo: Group) -> dict:
    return {
        "alumnos": sum(1 for a in grupo.alumnos if a.activo),
        "actividades": len(grupo.actividades),
        "evaluaciones": len(grupo.evaluaciones),
    }


@router.get("/{grupo_id}")
def detalle(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    return {**_a_dict(grupo), "resumen": _resumen(grupo)}


@router.post("", status_code=201)
def crear(body: GrupoIn, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exigir_membresia(db, usuario, body.institucion_id)
    grupo = Group(owner_id=usuario.id, **body.model_dump())
    db.add(grupo)
    db.commit()
    db.refresh(grupo)
    registrar(db, usuario.id, "grupo.crear", f"id={grupo.id}")
    return _a_dict(grupo)


@router.put("/{grupo_id}")
def actualizar(
    grupo_id: int,
    body: GrupoEditar,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    grupo = _obtener_propio(db, usuario, grupo_id)
    for campo, valor in body.model_dump().items():
        setattr(grupo, campo, valor)
    db.commit()
    db.refresh(grupo)
    registrar(db, usuario.id, "grupo.actualizar", f"id={grupo.id}")
    return _a_dict(grupo)


@router.delete("/{grupo_id}", status_code=204)
def eliminar(grupo_id: int, usuario: User = Depends(get_current_user), db: Session = Depends(get_db)):
    grupo = _obtener_propio(db, usuario, grupo_id)
    grupo_id_eliminado = grupo.id
    db.delete(grupo)
    db.commit()
    registrar(db, usuario.id, "grupo.eliminar", f"id={grupo_id_eliminado}")
    return Response(status_code=204)
