from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import Institucion, Membresia, User


def membresia_de(db: Session, usuario: User, institucion_id: int) -> Membresia | None:
    return (
        db.query(Membresia)
        .filter(Membresia.user_id == usuario.id, Membresia.institucion_id == institucion_id)
        .first()
    )


def exigir_membresia(db: Session, usuario: User, institucion_id: int) -> Institucion:
    """Confirma que el usuario pertenece a la institución y que esta sigue activa.

    Un administrador global no obtiene acceso académico por ser administrador: debe
    tener membresía como cualquier docente.
    """
    institucion = db.get(Institucion, institucion_id)
    if institucion is None:
        raise HTTPException(status_code=404, detail="Institución no encontrada")
    if membresia_de(db, usuario, institucion_id) is None:
        raise HTTPException(status_code=403, detail="No pertenece a esta institución")
    if not institucion.activa:
        raise HTTPException(status_code=403, detail="La institución está desactivada")
    return institucion
