"""Punto de entrada del backend empaquetado para la versión de escritorio.

Electron lo ejecuta como proceso hijo. Recibe el puerto por argumento y la carpeta de datos
por la variable DATA_DIR, que apunta a la carpeta de datos del usuario de Windows.
"""

import argparse
import os

os.environ.setdefault("MODO", "escritorio")

import uvicorn  # noqa: E402

from app.main import app  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Backend local de Copiloto Pedagógico")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
