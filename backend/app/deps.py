import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import decode_token

_bearer = HTTPBearer(auto_error=False)

ROLES_ADMINISTRACION = ("admin", "desarrollador")


def get_current_user(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if credenciales is None:
        raise HTTPException(status_code=401, detail="Inicie sesión para continuar")
    try:
        payload = decode_token(credenciales.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="La sesión no es válida o venció")
    usuario = db.get(User, int(payload["sub"]))
    if usuario is None:
        raise HTTPException(status_code=401, detail="La sesión no es válida o venció")
    return usuario


def es_administrador(usuario: User) -> bool:
    """Administrador de la aplicación. El desarrollador también lo es; ninguno ve contenido de otras cuentas."""
    return usuario.role in ROLES_ADMINISTRACION


def require_admin(usuario: User = Depends(get_current_user)) -> User:
    if not es_administrador(usuario):
        raise HTTPException(status_code=403, detail="Se requiere rol de administrador")
    return usuario


def require_desarrollador(usuario: User = Depends(get_current_user)) -> User:
    """Solo la persona desarrolladora de la plataforma. Un administrador no basta."""
    if usuario.role != "desarrollador":
        raise HTTPException(status_code=403, detail="Solo la persona desarrolladora de la plataforma puede configurar la IA")
    return usuario
