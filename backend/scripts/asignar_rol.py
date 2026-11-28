"""Asigna un rol a una cuenta existente. Solo se ejecuta en el servidor, nunca desde la aplicación.

Uso (desde la carpeta backend):
    python scripts/asignar_rol.py <usuario> desarrollador
    python scripts/asignar_rol.py <usuario> admin
    python scripts/asignar_rol.py <usuario> docente

El rol «desarrollador» es el único que puede configurar la IA del servidor.
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

ROLES = ("docente", "admin", "desarrollador")


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[2] not in ROLES:
        print(__doc__)
        return 2
    usuario_buscado, rol = argv[1].strip(), argv[2]

    from app.db import init_db, nueva_sesion
    from app.models import User

    init_db()
    sesion = nueva_sesion()
    try:
        usuario = sesion.query(User).filter(User.username == usuario_buscado).one_or_none()
        if usuario is None:
            print(f"No existe la cuenta «{usuario_buscado}».")
            return 1
        anterior = usuario.role
        usuario.role = rol
        sesion.commit()
        print(f"Cuenta «{usuario_buscado}»: rol {anterior} → {rol}.")
        return 0
    finally:
        sesion.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
