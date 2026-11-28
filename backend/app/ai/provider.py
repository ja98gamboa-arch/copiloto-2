"""Adaptadores de proveedores de IA. Las rutas no dependen de ningún proveedor concreto.

Familias soportadas:
- anthropic: API de Anthropic (Claude).
- gemini: API de Google Gemini.
- openai: cualquier servicio compatible con la API de OpenAI (OpenAI, Groq, Mistral, DeepSeek,
  OpenRouter, Ollama, LM Studio, etc.). Basta con indicar la dirección base del servicio.

La identificación de un proveedor no depende del prefijo de la llave: se consulta la lista de
modelos de cada API oficial y gana la que responde con éxito. El prefijo solo decide el orden.
"""

import base64
import json
import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from ..cifrado import descifrar
from ..config import get_settings
from ..db import nueva_sesion
from ..models import ConfiguracionIA

MODELO_ANTHROPIC_POR_DEFECTO = "claude-sonnet-5-5"

MENSAJE_NO_DISPONIBLE = "El servicio de IA no está disponible temporalmente."

SYSTEM_PROMPT = (
    "Eres el asistente de planeación didáctica del Copiloto Pedagógico. "
    "Responde en español. Basa tus respuestas solo en información proporcionada y autorizada. "
    "Si no tienes una fuente para afirmar algo, dilo claramente. "
    "No asignes calificaciones finales ni inventes datos de alumnos."
)

PROVEEDORES = ("anthropic", "gemini", "openai")
NOMBRES_PROVEEDOR = {"anthropic": "Anthropic Claude", "gemini": "Google Gemini", "openai": "OpenAI y compatibles"}
BASE_URL_OPENAI_POR_DEFECTO = "https://api.openai.com/v1"

MOTIVOS = {
    "llave_invalida": "La API Key no es válida o fue revocada.",
    "sin_permiso": "Falta de permisos: la llave no tiene acceso a este servicio o modelo.",
    "modelo_no_disponible": "El modelo no existe o no está disponible para esta llave.",
    "cuota": "Se alcanzó la cuota o el límite de uso de la cuenta.",
    "conexion": "No se pudo conectar con el servicio. Revise la conexión a internet.",
    "direccion": "La dirección del servicio no es correcta.",
    "solicitud_invalida": "El servicio rechazó la solicitud.",
    "sin_modelos": "La llave es válida, pero no tiene modelos de chat disponibles.",
    "no_detectado": "No se pudo identificar el proveedor con esta llave. Elija el proveedor y escriba el modelo.",
    "desconocido": "El servicio de IA devolvió un error inesperado.",
}


class IAError(Exception):
    """El proveedor no respondió, rechazó la solicitud o devolvió un error."""

    def __init__(self, mensaje: str = "El servicio de IA no respondió", motivo: str = "desconocido", detalle: str = ""):
        super().__init__(mensaje)
        self.motivo = motivo
        self.detalle = detalle


def explicar(exc: IAError) -> str:
    """Texto claro para el usuario, con el mensaje original del proveedor cuando lo hay."""
    base = MOTIVOS.get(exc.motivo, MOTIVOS["desconocido"])
    return f"{base} Detalle del proveedor: {exc.detalle}" if exc.detalle else base


class SinProveedor:
    """Modo sin IA: se usa mientras el servidor no tenga una configuración activa."""

    nombre = "ninguno"

    def responder(self, mensaje: str, sistema: str | None = None, max_tokens: int | None = None) -> str:
        raise IAError(MENSAJE_NO_DISPONIBLE)

    def transcribir_imagen(self, png: bytes, instruccion: str) -> str:
        raise IAError(MENSAJE_NO_DISPONIBLE)


# ---------- Errores ----------

def _mensaje_del_proveedor(cuerpo: str) -> str:
    try:
        datos = json.loads(cuerpo)
    except ValueError:
        return cuerpo.strip()[:200]
    error = datos.get("error", datos) if isinstance(datos, dict) else datos
    texto = (error.get("message") or error.get("detail") or "") if isinstance(error, dict) else str(error)
    return str(texto).strip()[:200]


def _motivo(codigo: int, cuerpo: str, contexto: str) -> str:
    t = cuerpo.lower()
    if "api key not valid" in t or "api_key_invalid" in t or "invalid x-api-key" in t or "incorrect api key" in t or codigo == 401:
        return "llave_invalida"
    if codigo == 429 or "quota" in t or "credit balance" in t or "billing" in t:
        return "cuota"
    if codigo == 403:
        return "sin_permiso"
    if codigo == 404:
        return "direccion" if contexto == "listar" else "modelo_no_disponible"
    if codigo == 400:
        return "solicitud_invalida"
    return "desconocido"


def _error_http(respuesta, contexto: str) -> IAError:
    cuerpo = getattr(respuesta, "text", "") or ""
    codigo = respuesta.status_code
    return IAError(
        f"El servicio de IA respondió con error {codigo}",
        motivo=_motivo(codigo, cuerpo, contexto),
        detalle=_mensaje_del_proveedor(cuerpo),
    )


def _detalle_de_conexion(exc: Exception) -> str:
    """Tipo y texto del error de red, para diagnosticar (timeout, certificado, proxy, DNS)."""
    texto = str(exc).strip() or "sin texto"
    return f"{type(exc).__name__}: {texto}"[:200]


def _get_json(url: str, cabeceras: dict, timeout: float, params: dict | None = None, contexto: str = "listar") -> dict:
    try:
        respuesta = httpx.get(url, headers=cabeceras, params=params, timeout=timeout)
    except httpx.HTTPError as exc:
        raise IAError("El servicio de IA no respondió", motivo="conexion", detalle=_detalle_de_conexion(exc)) from exc
    if respuesta.status_code >= 400:
        raise _error_http(respuesta, contexto)
    try:
        return respuesta.json()
    except ValueError as exc:
        raise IAError("La respuesta de la IA no es válida") from exc


def _post_json(url: str, cuerpo: dict, cabeceras: dict, timeout: float) -> dict:
    try:
        respuesta = httpx.post(url, json=cuerpo, headers=cabeceras, timeout=timeout)
    except httpx.HTTPError as exc:
        raise IAError("El servicio de IA no respondió", motivo="conexion", detalle=_detalle_de_conexion(exc)) from exc
    if respuesta.status_code >= 400:
        raise _error_http(respuesta, "chat")
    try:
        return respuesta.json()
    except ValueError as exc:
        raise IAError("La respuesta de la IA no es válida") from exc


def _error_anthropic(exc) -> IAError:
    codigo = getattr(exc, "status_code", 0) or 0
    texto = str(exc)
    coincidencia = re.search(r"'message': '([^']+)'", texto) or re.search(r'"message": "([^"]+)"', texto)
    mensaje = coincidencia.group(1) if coincidencia else (getattr(exc, "message", None) or _mensaje_del_proveedor(texto))
    return IAError(
        f"El servicio de IA respondió con error {codigo}",
        motivo=_motivo(codigo, texto, "chat"),
        detalle=str(mensaje).strip()[:200],
    )


# ---------- Adaptadores de chat ----------

class ProveedorAnthropic:
    nombre = "anthropic"

    def __init__(self, api_key: str, modelo: str, timeout: float, reintentos: int):
        import anthropic

        self.modelo = modelo
        self._cliente = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=reintentos)

    def _tratar_error(self, exc):
        import anthropic

        if isinstance(exc, anthropic.APIStatusError):
            return _error_anthropic(exc)
        if isinstance(exc, anthropic.APIConnectionError):
            return IAError("El servicio de IA no respondió", motivo="conexion")
        return IAError("El servicio de IA no respondió")

    def responder(self, mensaje: str, sistema: str | None = None, max_tokens: int | None = None) -> str:
        import anthropic

        try:
            respuesta = self._cliente.messages.create(
                model=self.modelo,
                max_tokens=max_tokens or 1024,
                system=sistema or SYSTEM_PROMPT,
                messages=[{"role": "user", "content": mensaje}],
            )
        except anthropic.APIError as exc:
            raise self._tratar_error(exc) from exc
        textos = [bloque.text for bloque in respuesta.content if getattr(bloque, "type", "") == "text"]
        return "\n".join(textos).strip()

    def transcribir_imagen(self, png: bytes, instruccion: str) -> str:
        import anthropic

        imagen = base64.b64encode(png).decode("ascii")
        try:
            respuesta = self._cliente.messages.create(
                model=self.modelo,
                max_tokens=2000,
                system=SYSTEM_PROMPT,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": imagen}},
                        {"type": "text", "text": instruccion},
                    ],
                }],
            )
        except anthropic.APIError as exc:
            raise self._tratar_error(exc) from exc
        textos = [bloque.text for bloque in respuesta.content if getattr(bloque, "type", "") == "text"]
        return "\n".join(textos).strip()


class ProveedorCompatible:
    """API de chat compatible con OpenAI: /chat/completions."""

    nombre = "openai"

    def __init__(self, api_key: str, modelo: str, base_url: str, timeout: float, reintentos: int):
        self.modelo = modelo
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._cabeceras = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._timeout = timeout

    def _consultar(self, mensajes: list, max_tokens: int) -> str:
        datos = _post_json(
            self._url,
            {"model": self.modelo, "messages": mensajes, "max_tokens": max_tokens},
            self._cabeceras,
            self._timeout,
        )
        try:
            contenido = datos["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise IAError("La respuesta de la IA no tiene texto") from exc
        return (contenido or "").strip()

    def responder(self, mensaje: str, sistema: str | None = None, max_tokens: int | None = None) -> str:
        return self._consultar(
            [{"role": "system", "content": sistema or SYSTEM_PROMPT}, {"role": "user", "content": mensaje}],
            max_tokens or 1024,
        )

    def transcribir_imagen(self, png: bytes, instruccion: str) -> str:
        url = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
        return self._consultar(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": url}},
                    {"type": "text", "text": instruccion},
                ]},
            ],
            2000,
        )


class ProveedorGemini:
    """API de Google Gemini: generateContent."""

    nombre = "gemini"

    def __init__(self, api_key: str, modelo: str, timeout: float, reintentos: int):
        self.modelo = modelo
        self._url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        self._cabeceras = {"x-goog-api-key": api_key}
        self._timeout = timeout

    def _consultar(self, partes: list, sistema: str, max_tokens: int) -> str:
        datos = _post_json(
            self._url,
            {
                "systemInstruction": {"parts": [{"text": sistema}]},
                "contents": [{"role": "user", "parts": partes}],
                "generationConfig": {"maxOutputTokens": max_tokens},
            },
            self._cabeceras,
            self._timeout,
        )
        try:
            textos = [p["text"] for p in datos["candidates"][0]["content"]["parts"] if "text" in p]
        except (KeyError, IndexError, TypeError) as exc:
            raise IAError("La respuesta de la IA no tiene texto") from exc
        return "\n".join(textos).strip()

    def responder(self, mensaje: str, sistema: str | None = None, max_tokens: int | None = None) -> str:
        return self._consultar([{"text": mensaje}], sistema or SYSTEM_PROMPT, max_tokens or 1024)

    def transcribir_imagen(self, png: bytes, instruccion: str) -> str:
        imagen = base64.b64encode(png).decode("ascii")
        partes = [{"inline_data": {"mime_type": "image/png", "data": imagen}}, {"text": instruccion}]
        return self._consultar(partes, SYSTEM_PROMPT, 2000)


# ---------- Modelos disponibles ----------

PALABRAS_NO_DE_CHAT = ("embed", "whisper", "tts", "dall-e", "moderation", "transcribe", "image", "audio", "realtime")
PREFIJOS_CHAT_OPENAI = ("gpt-", "o1", "o3", "o4", "chatgpt-")
EXCLUIR_GEMINI = ("preview", "exp", "image", "tts", "live", "embedding", "native-audio", "thinking")


def listar_modelos(proveedor: str, llave: str, base_url: str | None = None, timeout: float = 20.0) -> list[dict]:
    """Pregunta a la API oficial qué modelos puede usar esta llave. Devuelve [{id, nombre}] ordenados."""
    if proveedor == "anthropic":
        datos = _get_json(
            "https://api.anthropic.com/v1/models",
            {"x-api-key": llave, "anthropic-version": "2023-06-01"},
            timeout,
            {"limit": 100},
        )
        modelos = [{"id": m["id"], "nombre": m.get("display_name") or m["id"]} for m in datos.get("data", []) if m.get("id")]
    elif proveedor == "gemini":
        datos = _get_json(
            "https://generativelanguage.googleapis.com/v1beta/models",
            {"x-goog-api-key": llave},
            timeout,
            {"pageSize": 200},
        )
        modelos = []
        for m in datos.get("models", []):
            if "generateContent" not in m.get("supportedGenerationMethods", []):
                continue
            nombre = str(m.get("name", "")).removeprefix("models/")
            if nombre:
                modelos.append({"id": nombre, "nombre": m.get("displayName") or nombre})
    else:
        url = (base_url or BASE_URL_OPENAI_POR_DEFECTO).rstrip("/")
        oficial = urlparse(url).hostname == "api.openai.com"
        cabeceras = {"Authorization": f"Bearer {llave}"} if llave else {}
        datos = _get_json(url + "/models", cabeceras, timeout)
        ids = sorted({m["id"] for m in datos.get("data", []) if isinstance(m, dict) and m.get("id")})
        modelos = []
        for i in ids:
            bajo = i.lower()
            if any(p in bajo for p in PALABRAS_NO_DE_CHAT):
                continue
            if oficial and not bajo.startswith(PREFIJOS_CHAT_OPENAI):
                continue
            modelos.append({"id": i, "nombre": i})
    return sorted(modelos, key=lambda m: m["id"])


def elegir_modelo(proveedor: str, modelos: list[dict]) -> str | None:
    """Elige un modelo predeterminado solo entre los que la API devolvió."""
    ids = [m["id"] for m in modelos]
    if not ids:
        return None
    if len(ids) == 1:
        return ids[0]
    if proveedor == "gemini":
        estables = [i for i in ids if not any(x in i for x in EXCLUIR_GEMINI)] or ids
        if "gemini-2.5-flash" in estables:
            return "gemini-2.5-flash"
        flash = [i for i in estables if "flash" in i and "lite" not in i]
        return max(flash or estables)
    if proveedor == "anthropic":
        for familia in ("sonnet", "haiku", "opus"):
            candidatos = [i for i in ids if familia in i]
            if candidatos:
                return max(candidatos)
        return ids[0]
    for base in ("gpt-4.1-mini", "gpt-4o-mini", "gpt-4.1", "gpt-4o"):
        candidatos = [i for i in ids if i == base or i.startswith(base + "-")]
        if candidatos:
            return min(candidatos, key=len)  # el alias, no la versión con fecha
    return ids[0]


@dataclass
class Deteccion:
    proveedor: str
    modelos: list


def _orden_de_prueba(llave: str) -> list[str]:
    orden = list(PROVEEDORES)
    if llave.startswith("sk-ant-"):
        primero = "anthropic"
    elif llave.startswith(("AIza", "AQ.")):
        primero = "gemini"
    elif llave.startswith("sk-"):
        primero = "openai"
    else:
        return orden
    orden.remove(primero)
    return [primero] + orden


def detectar_proveedor(llave: str, timeout: float = 20.0) -> Deteccion:
    """Identifica el proveedor de una llave consultando sus APIs oficiales.

    Una llave se considera de un proveedor cuando su lista de modelos responde con éxito.
    Si un proveedor reconoce la llave pero la rechaza por permisos o cuota, ese error se informa tal cual.
    """
    fallos: list[IAError] = []
    for proveedor in _orden_de_prueba(llave):
        try:
            modelos = listar_modelos(proveedor, llave, None, timeout)
        except IAError as exc:
            fallos.append(exc)
            continue
        if not modelos:
            raise IAError(MOTIVOS["sin_modelos"], motivo="sin_modelos")
        return Deteccion(proveedor=proveedor, modelos=modelos)
    reconocidas = [f for f in fallos if f.motivo not in ("llave_invalida", "conexion")]
    if reconocidas:
        raise reconocidas[0]
    if fallos and all(f.motivo == "conexion" for f in fallos):
        raise IAError("No se pudo conectar con los servicios de IA", motivo="conexion")
    raise IAError(MOTIVOS["no_detectado"], motivo="no_detectado")


def probar_conexion(proveedor: str, llave: str, modelo: str, base_url: str | None, timeout: float) -> None:
    """Solicitud real y mínima con el modelo elegido. Lanza IAError con el motivo si falla."""
    adaptador = crear_proveedor(
        proveedor=proveedor, llave=llave, modelo=modelo, base_url=base_url, timeout=timeout, reintentos=0
    )
    adaptador.responder("Responde solo con la palabra ok.", sistema="Responde solo con la palabra ok.", max_tokens=5)


# ---------- Configuración de la cuenta y del servidor ----------

def validar_base_url(base_url: str) -> str:
    """Acepta solo http(s). Bloquea direcciones de metadatos de la nube; permite localhost para Ollama o LM Studio."""
    url = base_url.strip().rstrip("/")
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise ValueError("La dirección debe empezar con https:// (o http://localhost para servicios locales).")
    host = partes.hostname.lower()
    local = host in ("localhost", "127.0.0.1", "::1")
    if partes.scheme == "http" and not local:
        raise ValueError("Use https:// para servicios remotos. http:// solo se permite en localhost.")
    if host.startswith("169.254.") or host == "metadata.google.internal":
        raise ValueError("Esa dirección no está permitida.")
    return url


def crear_proveedor(proveedor: str, llave: str, modelo: str, base_url: str | None, timeout: float, reintentos: int):
    if proveedor == "anthropic":
        return ProveedorAnthropic(api_key=llave, modelo=modelo, timeout=timeout, reintentos=reintentos)
    if proveedor == "gemini":
        return ProveedorGemini(api_key=llave, modelo=modelo, timeout=timeout, reintentos=reintentos)
    if proveedor == "openai":
        return ProveedorCompatible(
            api_key=llave,
            modelo=modelo,
            base_url=base_url or BASE_URL_OPENAI_POR_DEFECTO,
            timeout=timeout,
            reintentos=reintentos,
        )
    raise IAError("Proveedor de IA no soportado")


@dataclass(frozen=True)
class ConfiguracionServidor:
    """Configuración de IA del servidor, lista para usarse. Nunca sale del backend."""

    proveedor: str
    modelo: str
    base_url: str | None
    llave: str


def configuracion_activa() -> ConfiguracionServidor | None:
    """La configuración del servidor si está activa y completa; None si no se puede usar."""
    sesion = nueva_sesion()
    try:
        fila = sesion.get(ConfiguracionIA, 1)
        if fila is None or not fila.activo or fila.proveedor not in PROVEEDORES or not fila.modelo:
            return None
        try:
            llave = descifrar(fila.llave) or ""
        except ValueError:
            return None
        if fila.proveedor == "openai":
            # Un servicio compatible puede no pedir llave (Ollama, LM Studio); OpenAI sí la pide.
            if not llave and urlparse(fila.base_url or BASE_URL_OPENAI_POR_DEFECTO).hostname == "api.openai.com":
                return None
        elif not llave:
            return None
        return ConfiguracionServidor(proveedor=fila.proveedor, modelo=fila.modelo, base_url=fila.base_url, llave=llave)
    finally:
        sesion.close()


def ia_configurada() -> bool:
    return configuracion_activa() is not None


def obtener_proveedor(usuario=None):
    """Adaptador del servidor. Es el mismo para todas las cuentas; sin configuración activa, modo sin IA.

    El parámetro usuario se conserva por compatibilidad: ninguna cuenta tiene proveedor propio.
    """
    cfg = configuracion_activa()
    if cfg is None:
        return SinProveedor()
    s = get_settings()
    return crear_proveedor(
        proveedor=cfg.proveedor,
        llave=cfg.llave,
        modelo=cfg.modelo,
        base_url=cfg.base_url,
        timeout=s.ai_timeout_seconds,
        reintentos=s.ai_max_retries,
    )
