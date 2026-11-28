from fastapi import FastAPI, Request

# La interfaz solo puede cargar recursos de su propio origen. No hay scripts ni estilos externos.
POLITICA_CONTENIDO = (
    "default-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self' 'wasm-unsafe-eval'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


def instalar_encabezados_seguridad(app: FastAPI) -> None:
    """Agrega encabezados de seguridad del navegador a todas las respuestas (solo modo servidor)."""

    @app.middleware("http")
    async def encabezados(request: Request, call_next):
        respuesta = await call_next(request)
        respuesta.headers["Content-Security-Policy"] = POLITICA_CONTENIDO
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        respuesta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        # El servidor real va detrás de un proxy HTTPS, así que el esquema llega como http: se envía siempre.
        respuesta.headers["Strict-Transport-Security"] = "max-age=31536000"
        return respuesta
