from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# Carpeta del proyecto: backend/app/config.py -> dos niveles arriba es la raíz, donde vive dist/ tras npm run build.
RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
JWT_SECRET_MINIMO = 32


class Settings(BaseSettings):
    """Configuración leída de variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # escritorio: backend local para Electron, una base de datos por computadora.
    # servidor: backend para navegadores, sirve la interfaz web y exige seguridad reforzada.
    modo: Literal["escritorio", "servidor"] = "escritorio"

    data_dir: Path = Path("data")

    # Base de datos. Vacío = SQLite en data_dir. Para PostgreSQL: postgresql+psycopg://usuario:clave@servidor/base
    database_url: str = ""

    # Llave maestra del cifrado de las API Keys de IA. Si está vacía, se crea data/clave_cifrado.key.
    clave_cifrado: str = ""
    frontend_dir: Path = RAIZ_PROYECTO / "dist"

    jwt_secret: str = ""
    jwt_expire_minutes: int = 480

    # Límite de intentos de inicio de sesión por usuario y dirección IP.
    login_max_intentos: int = 5
    login_ventana_minutos: int = 15

    # Correo para verificar la cuenta y recuperar la contraseña. Sin estos datos, esas dos funciones
    # quedan no disponibles, pero el registro y el inicio de sesión siguen funcionando.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_usuario: str = ""
    smtp_clave: str = ""
    smtp_remitente: str = ""
    smtp_starttls: bool = True

    # La IA no se configura aquí: el proveedor, el modelo y la llave los define el desarrollador
    # desde Configuración > Inteligencia artificial, y se guardan en la base de datos del servidor.
    ai_timeout_seconds: float = 30.0
    ai_max_retries: int = 2

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,null"

    def validar_para_modo(self) -> None:
        """Detiene el arranque si la configuración no es segura para el modo elegido."""
        if self.modo == "servidor":
            if len(self.jwt_secret) < JWT_SECRET_MINIMO:
                raise RuntimeError(
                    f"En modo servidor, JWT_SECRET debe tener al menos {JWT_SECRET_MINIMO} caracteres."
                )
            if not (self.frontend_dir / "index.html").is_file():
                raise RuntimeError(
                    f"No se encontró la interfaz web en {self.frontend_dir}. Ejecute «npm run build» primero."
                )


@lru_cache
def get_settings() -> Settings:
    return Settings()
