from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory = None


def init_db() -> None:
    """Crea el motor de base de datos y las tablas si no existen.

    Sin DATABASE_URL usa SQLite dentro de data_dir. Con DATABASE_URL (por ejemplo PostgreSQL)
    usa esa base; en ese caso el respaldo previo a una migración no copia un archivo.
    """
    global _engine, _session_factory
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    ruta_archivo = None
    if settings.database_url:
        _engine = create_engine(settings.database_url, pool_pre_ping=True)
    else:
        ruta_archivo = (settings.data_dir / "copiloto.db").resolve()
        _engine = create_engine(f"sqlite:///{ruta_archivo.as_posix()}", connect_args={"check_same_thread": False})
    _session_factory = sessionmaker(bind=_engine, autoflush=False)

    from . import models  # noqa: F401  (registra las tablas)

    _verificar_esquema(_engine)
    from .migracion import migrar

    migrar(_engine, ruta_archivo, settings.data_dir)
    Base.metadata.create_all(_engine)


def _verificar_esquema(engine) -> None:
    """Detiene el arranque si la base de datos es de una versión anterior sin instituciones.

    No se migran datos automáticamente: la base anterior se respalda y se reemplaza.
    """
    from sqlalchemy import inspect

    inspector = inspect(engine)
    if "groups" in inspector.get_table_names():
        columnas = {c["name"] for c in inspector.get_columns("groups")}
        if "institucion_id" not in columnas:
            raise RuntimeError(
                "La base de datos es de una versión anterior sin instituciones. "
                "Respáldela con scripts/respaldar.py, elimine el archivo copiloto.db de la carpeta de datos "
                "y vuelva a iniciar el backend."
            )


def nueva_sesion() -> Session:
    """Sesión propia para código que no recibe la de la petición (por ejemplo, el proveedor de IA). Cerrarla es responsabilidad de quien la pide."""
    if _session_factory is None:
        raise RuntimeError("La base de datos no está inicializada")
    return _session_factory()


def get_db() -> Iterator[Session]:
    if _session_factory is None:
        raise RuntimeError("La base de datos no está inicializada")
    db = _session_factory()
    try:
        yield db
    finally:
        db.close()
