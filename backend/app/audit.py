from sqlalchemy.orm import Session

from .models import AuditLog


def registrar(db: Session, user_id: int | None, accion: str, detalle: str = "") -> None:
    """Guarda una operación importante. No registra contenido sensible como el texto de las consultas."""
    db.add(AuditLog(user_id=user_id, accion=accion, detalle=detalle[:500]))
    db.commit()
