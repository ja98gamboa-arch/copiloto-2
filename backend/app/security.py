import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from .config import get_settings

_hasher = PasswordHasher()
_secreto_efimero: str | None = None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def _secreto() -> str:
    """Usa JWT_SECRET del .env. Si no existe, genera uno al iniciar (las sesiones se cierran al reiniciar)."""
    global _secreto_efimero
    configurado = get_settings().jwt_secret
    if configurado:
        return configurado
    if _secreto_efimero is None:
        _secreto_efimero = secrets.token_urlsafe(32)
    return _secreto_efimero


def create_token(user_id: int, role: str) -> str:
    expira = datetime.now(timezone.utc) + timedelta(minutes=get_settings().jwt_expire_minutes)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": expira}, _secreto(), algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, _secreto(), algorithms=["HS256"])
