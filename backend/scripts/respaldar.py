"""Crea una copia de respaldo de la base de datos y conserva las 14 más recientes.

Uso (desde la carpeta backend):
    python scripts/respaldar.py

Usa la API de respaldo de SQLite, así la copia es consistente aunque la app esté en uso.
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_BACKEND))

from app.config import get_settings  # noqa: E402

CONSERVAR = 14


def respaldar() -> Path:
    origen_dir = get_settings().data_dir
    if not origen_dir.is_absolute():
        origen_dir = RAIZ_BACKEND / origen_dir
    origen = origen_dir / "copiloto.db"
    if not origen.is_file():
        raise SystemExit(f"No se encontró la base de datos en {origen}.")

    carpeta = origen_dir / "respaldos"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"copiloto-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"

    with sqlite3.connect(origen) as fuente, sqlite3.connect(destino) as copia:
        fuente.backup(copia)

    respaldos = sorted(carpeta.glob("copiloto-*.db"), reverse=True)
    for viejo in respaldos[CONSERVAR:]:
        viejo.unlink()
    return destino


if __name__ == "__main__":
    ruta = respaldar()
    print(f"Respaldo creado: {ruta}")
