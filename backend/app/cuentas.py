"""Reglas de las cuentas personales: espacio de trabajo individual, códigos de un solo uso e invitaciones."""

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .models import Institucion, Membresia, TokenCuenta, User

PATRON_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PREFIJO_PERSONAL = "Espacio personal de "
NOMBRE_PERSONAL_PARA_MOSTRAR = "Trabajo individual"
ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin caracteres que se confunden (0/O, 1/I)


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def como_utc(valor: datetime) -> datetime:
    """SQLite devuelve fechas sin zona horaria; se asumen UTC, que es como se guardan."""
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


def normalizar_correo(correo: str) -> str:
    return correo.strip().lower()


def es_correo(valor: str) -> bool:
    return bool(PATRON_CORREO.match(valor))


def asegurar_espacio_personal(db: Session, usuario: User) -> Institucion:
    """Crea el espacio personal de la cuenta si no existe. Es la base del trabajo sin institución."""
    existente = (
        db.query(Institucion)
        .filter(Institucion.tipo == "personal", Institucion.propietario_id == usuario.id)
        .first()
    )
    if existente:
        return existente
    espacio = Institucion(
        nombre=f"{PREFIJO_PERSONAL}{usuario.username}",
        tipo="personal",
        propietario_id=usuario.id,
        activa=True,
    )
    db.add(espacio)
    db.flush()
    db.add(Membresia(user_id=usuario.id, institucion_id=espacio.id, rol="director"))
    db.commit()
    db.refresh(espacio)
    return espacio


def generar_codigo_invitacion() -> str:
    return "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(10))


def _huella(codigo: str) -> str:
    return hashlib.sha256(codigo.encode("utf-8")).hexdigest()


def crear_token_cuenta(db: Session, usuario: User, proposito: str, minutos: int) -> str:
    """Crea un código de un solo uso. Invalida los anteriores del mismo propósito."""
    ahora_utc = ahora()
    db.query(TokenCuenta).filter(
        TokenCuenta.user_id == usuario.id,
        TokenCuenta.proposito == proposito,
        TokenCuenta.usado_en.is_(None),
    ).update({TokenCuenta.usado_en: ahora_utc}, synchronize_session=False)
    codigo = secrets.token_urlsafe(18)
    db.add(
        TokenCuenta(
            user_id=usuario.id,
            proposito=proposito,
            huella=_huella(codigo),
            expira_en=ahora_utc + timedelta(minutes=minutos),
        )
    )
    db.commit()
    return codigo


def consumir_token_cuenta(db: Session, codigo: str, proposito: str) -> User | None:
    """Devuelve el usuario si el código es válido, no venció y no se usó. Lo marca como usado."""
    fila = (
        db.query(TokenCuenta)
        .filter(
            TokenCuenta.huella == _huella(codigo.strip()),
            TokenCuenta.proposito == proposito,
            TokenCuenta.usado_en.is_(None),
        )
        .first()
    )
    if fila is None or como_utc(fila.expira_en) < ahora():
        return None
    fila.usado_en = ahora()
    usuario = db.get(User, fila.user_id)
    db.commit()
    return usuario
