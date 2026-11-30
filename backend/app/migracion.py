"""Actualiza una base de datos existente sin borrar datos.

Las tablas nuevas las crea SQLAlchemy al iniciar. Las columnas nuevas de tablas que ya existen
se agregan aquí con ALTER TABLE, y solo si faltan. Antes de cambiar algo se guarda una copia
completa del archivo en data/respaldos/.

Las API Keys que cada cuenta guardó en versiones anteriores se borran de la base de datos:
desde ahora la IA es única del servidor y la configura el desarrollador. Esas llaves quedan
solo en la copia de respaldo.
"""

import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

COLUMNAS_NUEVAS = {
    "users": [
        ("nombre_completo", "VARCHAR(120)"),
        ("correo", "VARCHAR(120)"),
        ("correo_verificado", "BOOLEAN NOT NULL DEFAULT FALSE"),
        ("aviso_aceptado_en", "TIMESTAMP"),
        ("preferencias", "JSON"),
    ],
    "groups": [
        ("dias_clase", "JSON NOT NULL DEFAULT '[]'"),
    ],
    "sesiones_clase": [
        ("suspendida", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ],
    "instituciones": [
        ("tipo", "VARCHAR(20) NOT NULL DEFAULT 'institucional'"),
        ("propietario_id", "INTEGER REFERENCES users(id)"),
    ],
}

# Columnas de la configuración de IA por cuenta (versiones anteriores). Ya no se usan.
COLUMNAS_IA_RETIRADAS = ("llave_ia", "ia_proveedor", "ia_modelo", "ia_base_url")


def _pendientes(engine: Engine) -> list[tuple[str, str, str]]:
    inspector = inspect(engine)
    tablas = set(inspector.get_table_names())
    pendientes = []
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        if tabla not in tablas:
            continue
        existentes = {c["name"] for c in inspector.get_columns(tabla)}
        pendientes += [(tabla, nombre, definicion) for nombre, definicion in columnas if nombre not in existentes]
    return pendientes


def _cuentas_con_ia_propia(engine: Engine) -> int:
    """Cuántas cuentas tienen todavía una llave o un proveedor propio guardado."""
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return 0
    existentes = {c["name"] for c in inspector.get_columns("users")}
    presentes = [c for c in COLUMNAS_IA_RETIRADAS if c in existentes]
    if not presentes:
        return 0
    condicion = " OR ".join(f"{c} IS NOT NULL" for c in presentes)
    with engine.connect() as conexion:
        return conexion.execute(text(f"SELECT COUNT(*) FROM users WHERE {condicion}")).scalar() or 0


def migrar(engine: Engine, ruta_base: Path | None, carpeta_datos: Path) -> Path | None:
    """Devuelve la ruta de la copia de respaldo si hubo cambios; None si no hacía falta migrar."""
    pendientes = _pendientes(engine)
    con_ia_propia = _cuentas_con_ia_propia(engine)
    if not pendientes and not con_ia_propia:
        return None

    respaldo = None
    if ruta_base is not None:
        carpeta = carpeta_datos / "respaldos"
        carpeta.mkdir(parents=True, exist_ok=True)
        respaldo = carpeta / f"copiloto-antes-de-cuentas-{datetime.now():%Y%m%d-%H%M%S}.db"
        shutil.copy2(ruta_base, respaldo)

    with engine.begin() as conexion:
        for tabla, nombre, definicion in pendientes:
            conexion.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {definicion}"))
        conexion.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_correo ON users (correo)"))
        if con_ia_propia:
            inspector = inspect(engine)
            existentes = {c["name"] for c in inspector.get_columns("users")}
            for columna in COLUMNAS_IA_RETIRADAS:
                if columna in existentes:
                    conexion.execute(text(f"UPDATE users SET {columna} = NULL"))
    return respaldo
