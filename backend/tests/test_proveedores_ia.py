import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.provider import (
    ProveedorCompatible,
    ProveedorGemini,
    IAError,
    crear_proveedor,
    validar_base_url,
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("JWT_SECRET", "secreto-de-prueba-con-suficiente-longitud-123")
    monkeypatch.setenv("AI_PROVIDER", "none")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from app.config import get_settings
    from app.limite import intentos_login, intentos_registro

    intentos_login.limpiar_todo()
    intentos_registro.limpiar_todo()
    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as cliente:
        yield cliente
    get_settings.cache_clear()


def cabecera(t):
    return {"Authorization": f"Bearer {t}"}


def cuenta(client, usuario="docente_uno"):
    r = client.post("/auth/registro", json={
        "nombre_completo": "Persona Ejemplo", "correo": f"{usuario}@ejemplo.com", "username": usuario,
        "password": "clave-segura-1", "password_confirmacion": "clave-segura-1", "acepta_aviso": True})
    return r.json()["access_token"]


class Respuesta:
    def __init__(self, status, datos):
        self.status_code = status
        self._datos = datos

    def json(self):
        return self._datos


def test_adaptador_compatible_con_openai_arma_la_peticion_y_lee_el_texto(monkeypatch):
    capturado = {}

    def falso_post(url, json, headers, timeout):
        capturado.update(url=url, json=json, headers=headers)
        return Respuesta(200, {"choices": [{"message": {"content": " Hola "}}]})

    monkeypatch.setattr(httpx, "post", falso_post)
    p = ProveedorCompatible(api_key="k-123", modelo="modelo-x", base_url="https://api.ejemplo.com/v1/", timeout=5, reintentos=0)
    assert p.responder("hola", max_tokens=10) == "Hola"
    assert capturado["url"] == "https://api.ejemplo.com/v1/chat/completions"
    assert capturado["headers"] == {"Authorization": "Bearer k-123"}
    assert capturado["json"]["model"] == "modelo-x"


def test_servicio_local_sin_llave_no_envia_autorizacion(monkeypatch):
    capturado = {}
    monkeypatch.setattr(httpx, "post", lambda url, json, headers, timeout: capturado.update(h=headers) or Respuesta(200, {"choices": [{"message": {"content": "ok"}}]}))
    ProveedorCompatible(api_key="", modelo="llama", base_url="http://localhost:11434/v1", timeout=5, reintentos=0).responder("x")
    assert capturado["h"] == {}


def test_imagen_se_envia_como_data_url_en_openai(monkeypatch):
    capturado = {}
    monkeypatch.setattr(httpx, "post", lambda url, json, headers, timeout: capturado.update(j=json) or Respuesta(200, {"choices": [{"message": {"content": "texto"}}]}))
    p = ProveedorCompatible(api_key="k", modelo="m", base_url="https://x.com/v1", timeout=5, reintentos=0)
    assert p.transcribir_imagen(b"png", "lee esto") == "texto"
    url = capturado["j"]["messages"][1]["content"][0]["image_url"]["url"]
    assert url.startswith("data:image/png;base64,")


def test_adaptador_gemini_lee_el_texto_y_envia_la_llave_en_cabecera(monkeypatch):
    capturado = {}

    def falso_post(url, json, headers, timeout):
        capturado.update(url=url, headers=headers)
        return Respuesta(200, {"candidates": [{"content": {"parts": [{"text": "Respuesta"}]}}]})

    monkeypatch.setattr(httpx, "post", falso_post)
    p = ProveedorGemini(api_key="gemini-key-123456789012", modelo="gemini-test", timeout=5, reintentos=0)
    assert p.responder("hola") == "Respuesta"
    assert "gemini-test:generateContent" in capturado["url"]
    assert "key" not in capturado["url"]
    assert capturado["headers"]["x-goog-api-key"] == "gemini-key-123456789012"


def test_error_del_servicio_se_convierte_en_error_de_ia(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Respuesta(401, {}))
    with pytest.raises(IAError):
        ProveedorCompatible(api_key="mala", modelo="m", base_url="https://x.com/v1", timeout=5, reintentos=0).responder("x")


def test_direcciones_no_permitidas():
    assert validar_base_url("https://api.ejemplo.com/v1/") == "https://api.ejemplo.com/v1"
    assert validar_base_url("http://localhost:11434/v1") == "http://localhost:11434/v1"
    with pytest.raises(ValueError):
        validar_base_url("http://api.ejemplo.com/v1")
    with pytest.raises(ValueError):
        validar_base_url("https://169.254.169.254/latest")
    with pytest.raises(ValueError):
        validar_base_url("ftp://ejemplo.com")


def test_proveedor_desconocido_se_rechaza():
    with pytest.raises(IAError):
        crear_proveedor("otro", "k", "m", None, 5, 0)
