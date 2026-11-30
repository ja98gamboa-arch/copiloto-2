import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .db import init_db, nueva_sesion
from .models import User
from .routers import academico, alumnos, asistencia, auth, dosificacion, grupos, formatos, ia, instituciones, materiales, planeaciones
from .seguridad_web import instalar_encabezados_seguridad


def promover_desarrollador_inicial() -> None:
    """Si DESARROLLADOR_INICIAL trae un usuario existente, le asigna el rol desarrollador al arrancar.
    Sirve para el plan gratuito de Render, que no tiene terminal. Puede quitarse la variable después."""
    usuario = os.environ.get("DESARROLLADOR_INICIAL", "").strip()
    if not usuario:
        return
    sesion = nueva_sesion()
    try:
        cuenta = sesion.query(User).filter(User.username == usuario).first()
        if cuenta is not None and cuenta.role != "desarrollador":
            cuenta.role = "desarrollador"
            sesion.commit()
    finally:
        sesion.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    promover_desarrollador_inicial()
    yield


def crear_app() -> FastAPI:
    s = get_settings()
    s.validar_para_modo()

    app = FastAPI(title="Copiloto Pedagógico API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth.router)
    app.include_router(instituciones.router)
    app.include_router(grupos.router)
    app.include_router(alumnos.router)
    app.include_router(academico.router)
    app.include_router(asistencia.router)
    app.include_router(dosificacion.router)
    app.include_router(planeaciones.router)
    app.include_router(formatos.router)
    app.include_router(materiales.router)
    app.include_router(ia.router)

    @app.get("/salud")
    def salud():
        return {"ok": True}

    if s.modo == "servidor":
        instalar_encabezados_seguridad(app)
        # Montado al final: las rutas de la API tienen prioridad sobre los archivos de la interfaz.
        app.mount("/", StaticFiles(directory=s.frontend_dir, html=True), name="web")

    return app


app = crear_app()
