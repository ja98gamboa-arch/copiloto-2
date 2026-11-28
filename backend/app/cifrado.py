"""Cifrado en reposo de las llaves de IA (Fernet: AES-128 con firma).

La llave maestra sale de la variable CLAVE_CIFRADO. Si no existe, se crea una vez en
data/clave_cifrado.key y se reutiliza. Sin esa llave, las llaves guardadas no se pueden leer,
así que conviene respaldarla junto con la base de datos.
"""

import os
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from .config import get_settings

PREFIJO = "v1:"


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    s = get_settings()
    if s.clave_cifrado.strip():
        return Fernet(s.clave_cifrado.strip().encode())
    ruta = Path(s.data_dir) / "clave_cifrado.key"
    if ruta.exists():
        return Fernet(ruta.read_bytes().strip())
    ruta.parent.mkdir(parents=True, exist_ok=True)
    clave = Fernet.generate_key()
    ruta.write_bytes(clave)
    try:
        os.chmod(ruta, 0o600)
    except OSError:
        pass  # En Windows los permisos POSIX no aplican; la carpeta de datos ya es privada del usuario.
    return Fernet(clave)


def reiniciar_cache() -> None:
    """Olvida la llave cargada; útil en pruebas que cambian la carpeta de datos."""
    _fernet.cache_clear()


def cifrar(texto: str) -> str:
    return PREFIJO + _fernet().encrypt(texto.encode()).decode()


def descifrar(valor: str | None) -> str | None:
    """Devuelve la llave en claro. Un valor sin prefijo es una llave antigua; la migración la cifra."""
    if not valor:
        return None
    if not valor.startswith(PREFIJO):
        return valor
    try:
        return _fernet().decrypt(valor[len(PREFIJO):].encode()).decode()
    except InvalidToken as exc:
        raise ValueError("No se pudo leer la llave guardada. Vuelva a configurarla.") from exc
