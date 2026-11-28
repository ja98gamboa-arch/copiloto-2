"""Detección de modelos: cada proveedor devuelve solo los modelos de chat."""
import pytest

from app.ai import provider
from app.ai.provider import IAError, listar_modelos


class _Respuesta:
    def __init__(self, datos, status=200):
        self._datos = datos
        self.status_code = status
        self.text = str(datos)

    def json(self):
        return self._datos


def test_gemini_solo_modelos_que_generan_texto(monkeypatch):
    llamadas = {}

    def falso_get(url, headers=None, params=None, timeout=None):
        llamadas.update(url=url, headers=headers)
        return _Respuesta({"models": [
            {"name": "models/gemini-2.5-flash", "displayName": "Gemini 2.5 Flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
        ]})

    monkeypatch.setattr(provider.httpx, "get", falso_get)
    modelos = listar_modelos("gemini", "llave-de-prueba-larga-123", None, 5)
    assert modelos == [{"id": "gemini-2.5-flash", "nombre": "Gemini 2.5 Flash"}]
    assert llamadas["headers"] == {"x-goog-api-key": "llave-de-prueba-larga-123"}


def test_anthropic_usa_cabeceras_de_su_api(monkeypatch):
    llamadas = {}

    def falso_get(url, headers=None, params=None, timeout=None):
        llamadas.update(url=url, headers=headers)
        return _Respuesta({"data": [{"id": "claude-b", "display_name": "Claude B"}, {"id": "claude-a"}]})

    monkeypatch.setattr(provider.httpx, "get", falso_get)
    modelos = listar_modelos("anthropic", "sk-ant-prueba-larga-123456", None, 5)
    assert [m["id"] for m in modelos] == ["claude-a", "claude-b"]
    assert llamadas["headers"]["x-api-key"] == "sk-ant-prueba-larga-123456"
    assert llamadas["headers"]["anthropic-version"] == "2023-06-01"


def test_compatible_filtra_embeddings_y_audio(monkeypatch):
    def falso_get(url, headers=None, params=None, timeout=None):
        assert url == "http://localhost:11434/v1/models"
        assert headers == {}
        return _Respuesta({"data": [{"id": "llama3.2"}, {"id": "nomic-embed-text"}, {"id": "whisper-1"}, {"id": "qwen2.5"}]})

    monkeypatch.setattr(provider.httpx, "get", falso_get)
    modelos = listar_modelos("openai", "", "http://localhost:11434/v1", 5)
    assert [m["id"] for m in modelos] == ["llama3.2", "qwen2.5"]


def test_error_del_proveedor_se_reporta(monkeypatch):
    monkeypatch.setattr(provider.httpx, "get", lambda *a, **k: _Respuesta({}, status=401))
    with pytest.raises(IAError, match="401"):
        listar_modelos("gemini", "llave-mala-de-prueba-123", None, 5)
