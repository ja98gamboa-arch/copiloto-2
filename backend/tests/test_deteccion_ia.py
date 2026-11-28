"""Detección automática de proveedor y modelos, cifrado de llaves y motivos de error."""
import pytest
from fastapi.testclient import TestClient

from app.ai import provider
from app.ai.provider import IAError, detectar_proveedor, elegir_modelo
from app.cifrado import cifrar, descifrar, reiniciar_cache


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


def cuenta(client, usuario="docente_det"):
    """Cuenta desarrolladora: la configuración de IA es exclusiva de ese rol."""
    r = client.post("/auth/registro", json={
        "nombre_completo": "Persona Ejemplo", "correo": f"{usuario}@ejemplo.com", "username": usuario,
        "password": "clave-segura-1", "password_confirmacion": "clave-segura-1", "acepta_aviso": True})
    from app import db as bd
    from app.models import User

    sesion = bd.nueva_sesion()
    try:
        sesion.query(User).filter(User.username == usuario).one().role = "desarrollador"
        sesion.commit()
    finally:
        sesion.close()
    return r.json()["access_token"]


def fingir_listados(monkeypatch, respuestas):
    """respuestas: {proveedor: lista de modelos | IAError}. Registra el orden en que se consultan."""
    orden = []

    def falso(proveedor, llave, base_url=None, timeout=20.0):
        orden.append(proveedor)
        valor = respuestas[proveedor]
        if isinstance(valor, Exception):
            raise valor
        return valor

    monkeypatch.setattr(provider, "listar_modelos", falso)
    return orden


# ---------- Cifrado ----------

def test_llave_se_cifra_y_se_descifra(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    reiniciar_cache()
    texto = cifrar("sk-ant-api03-llave-secreta-0001")
    assert texto.startswith("v1:") and "llave-secreta" not in texto
    assert descifrar(texto) == "sk-ant-api03-llave-secreta-0001"


def test_valor_sin_prefijo_es_llave_antigua(monkeypatch):
    assert descifrar("clave-antigua-en-claro-123456") == "clave-antigua-en-claro-123456"
    assert descifrar(None) is None


def test_llave_con_otra_clave_maestra_no_se_lee(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    reiniciar_cache()
    texto = cifrar("llave-de-prueba-larga-123456")
    reiniciar_cache()
    from cryptography.fernet import Fernet
    monkeypatch.setattr("app.cifrado._fernet", lambda: Fernet(Fernet.generate_key()))
    with pytest.raises(ValueError, match="Vuelva a configurarla"):
        descifrar(texto)


# ---------- Detección ----------

def test_llave_con_prefijo_gemini_se_prueba_primero_pero_no_decide_sola(monkeypatch):
    modelos = [{"id": "gemini-2.5-flash", "nombre": "x"}]
    orden = fingir_listados(monkeypatch, {
        "gemini": IAError("rechazada", motivo="llave_invalida"),
        "anthropic": IAError("rechazada", motivo="llave_invalida"),
        "openai": [{"id": "gpt-4o", "nombre": "gpt-4o"}],
    })
    d = detectar_proveedor("AQ.llave-de-prueba-larga-123456")
    assert orden[0] == "gemini" and d.proveedor == "openai"
    assert d.modelos == [{"id": "gpt-4o", "nombre": "gpt-4o"}]


def test_ninguna_api_reconoce_la_llave(monkeypatch):
    fingir_listados(monkeypatch, {p: IAError("x", motivo="llave_invalida") for p in provider.PROVEEDORES})
    with pytest.raises(IAError) as info:
        detectar_proveedor("llave-desconocida-1234567890")
    assert info.value.motivo == "no_detectado"


def test_proveedor_que_reconoce_la_llave_informa_su_motivo(monkeypatch):
    fingir_listados(monkeypatch, {
        "anthropic": IAError("cuota", motivo="cuota"),
        "gemini": IAError("x", motivo="llave_invalida"),
        "openai": IAError("x", motivo="llave_invalida"),
    })
    with pytest.raises(IAError) as info:
        detectar_proveedor("sk-ant-api03-llave-de-prueba-123456")
    assert info.value.motivo == "cuota"


def test_sin_conexion_se_informa_como_conexion(monkeypatch):
    fingir_listados(monkeypatch, {p: IAError("x", motivo="conexion") for p in provider.PROVEEDORES})
    with pytest.raises(IAError) as info:
        detectar_proveedor("llave-de-prueba-123456789012")
    assert info.value.motivo == "conexion"


def test_proveedor_sin_modelos_de_chat(monkeypatch):
    fingir_listados(monkeypatch, {"anthropic": [], "gemini": [], "openai": []})
    with pytest.raises(IAError) as info:
        detectar_proveedor("llave-de-prueba-123456789012")
    assert info.value.motivo == "sin_modelos"


# ---------- Modelo predeterminado ----------

def test_si_hay_un_solo_modelo_se_selecciona_solo():
    assert elegir_modelo("gemini", [{"id": "gemini-unico", "nombre": "x"}]) == "gemini-unico"


def test_gemini_prefiere_flash_estable_entre_los_detectados():
    modelos = [{"id": i, "nombre": i} for i in ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-preview-05-20"]]
    assert elegir_modelo("gemini", modelos) == "gemini-2.5-flash"


def test_claude_prefiere_sonnet_mas_reciente():
    modelos = [{"id": i, "nombre": i} for i in ["claude-haiku-4", "claude-sonnet-4-20250514", "claude-sonnet-4-5-20250929"]]
    assert elegir_modelo("anthropic", modelos) == "claude-sonnet-4-5-20250929"


def test_openai_prefiere_alias_no_version_fechada():
    modelos = [{"id": i, "nombre": i} for i in ["gpt-4o-mini-2024-07-18", "gpt-4o-mini", "gpt-4o"]]
    assert elegir_modelo("openai", modelos) == "gpt-4o-mini"


# ---------- Endpoints ----------

def test_detectar_devuelve_proveedor_modelos_y_sugerido_sin_guardar(client, monkeypatch):
    fingir_listados(monkeypatch, {
        "gemini": [{"id": "gemini-2.5-flash", "nombre": "Gemini 2.5 Flash"}, {"id": "gemini-2.5-pro", "nombre": "Pro"}],
        "anthropic": IAError("x", motivo="llave_invalida"),
        "openai": IAError("x", motivo="llave_invalida"),
    })
    t = cuenta(client)
    r = client.post("/ia/detectar", headers=cabecera(t), json={"llave": "AQ.llave-de-prueba-123456789"})
    datos = r.json()
    assert r.status_code == 200 and datos["ok"] is True
    assert datos["proveedor"] == "gemini" and datos["modelo_sugerido"] == "gemini-2.5-flash"
    assert len(datos["modelos"]) == 2 and datos["pasos"]
    assert client.get("/ia/estado", headers=cabecera(t)).json()["configurada"] is False


def test_detectar_con_llave_invalida_explica_el_motivo(client, monkeypatch):
    fingir_listados(monkeypatch, {p: IAError("x", motivo="llave_invalida") for p in provider.PROVEEDORES})
    t = cuenta(client, "docente_det2")
    datos = client.post("/ia/detectar", headers=cabecera(t), json={"llave": "llave-mala-de-prueba-123456"}).json()
    assert datos["ok"] is False and datos["motivo"] == "no_detectado"
    assert "elija el proveedor" in datos["mensaje"].lower()


def test_guardar_cifra_la_llave_y_conserva_la_anterior_si_el_campo_va_vacio(client, monkeypatch, tmp_path):
    from app import db as bd
    from app.models import ConfiguracionIA

    t = cuenta(client, "docente_det3")
    r1 = client.put("/ia/configuracion", headers=cabecera(t), json={"proveedor": "gemini", "modelo": "gemini-2.5-flash", "llave": "AQ.llave-original-de-prueba-99"})
    r2 = client.put("/ia/configuracion", headers=cabecera(t), json={"proveedor": "gemini", "modelo": "gemini-2.5-pro", "llave": ""})
    assert r1.status_code == 200 and r2.status_code == 200
    sesion = bd.nueva_sesion()
    try:
        guardada = sesion.get(ConfiguracionIA, 1).llave
    finally:
        sesion.close()
    assert guardada.startswith("v1:") and "llave-original" not in guardada
    assert descifrar(guardada) == "AQ.llave-original-de-prueba-99"
    datos = client.get("/ia/configuracion", headers=cabecera(t)).json()
    assert datos["modelo"] == "gemini-2.5-pro" and "llave-original" not in str(datos)


def test_probar_informa_motivo_sin_bloquear(client, monkeypatch):
    t = cuenta(client, "docente_det4")

    def falla(*a, **k):
        raise IAError("El servicio de IA respondió con error 429", motivo="cuota", detalle="quota exceeded")

    monkeypatch.setattr(provider, "probar_conexion", falla)
    monkeypatch.setattr("app.routers.ia.probar_conexion", falla)
    r = client.post("/ia/probar", headers=cabecera(t), json={"proveedor": "gemini", "modelo": "gemini-2.5-flash", "llave": "AQ.llave-de-prueba-123456789"})
    assert r.status_code == 200
    assert r.json()["ok"] is False and r.json()["motivo"] == "cuota" and "quota exceeded" in r.json()["mensaje"]
