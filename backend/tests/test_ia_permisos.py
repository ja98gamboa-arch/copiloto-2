"""La configuración de IA es exclusiva de la persona desarrolladora.

Se prueban los tipos de cuenta (docente, administrador, desarrollador) contra cada ruta técnica,
que la API nunca devuelve la llave y que todas las cuentas usan la configuración del servidor.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.ai import provider
from app.ai.provider import IAError

LLAVE = "sk-ant-api03-llave-de-prueba-ABCDEF123456"
MENSAJE_NO_DISPONIBLE = "El servicio de IA no está disponible temporalmente."
RAIZ_BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("JWT_SECRET", "secreto-de-prueba-con-suficiente-longitud-123")
    from app.cifrado import reiniciar_cache
    from app.config import get_settings
    from app.limite import intentos_login, intentos_registro

    intentos_login.limpiar_todo()
    intentos_registro.limpiar_todo()
    get_settings.cache_clear()
    reiniciar_cache()
    from app.main import app

    with TestClient(app) as cliente:
        yield cliente
    get_settings.cache_clear()


def registrar(client, usuario):
    r = client.post("/auth/registro", json={
        "nombre_completo": "Persona Ejemplo", "correo": f"{usuario}@ejemplo.com", "username": usuario,
        "password": "clave-segura-1", "password_confirmacion": "clave-segura-1", "acepta_aviso": True})
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def cambiar_rol(usuario, rol):
    from app import db as bd
    from app.models import User

    sesion = bd.nueva_sesion()
    try:
        sesion.query(User).filter(User.username == usuario).one().role = rol
        sesion.commit()
    finally:
        sesion.close()


@pytest.fixture
def cuentas(client):
    """La primera cuenta registrada es administradora por diseño. Luego se crean docente y desarrolladora."""
    tokens = {
        "admin": registrar(client, "admin_inicial"),
        "docente": registrar(client, "docente_uno"),
        "desarrollador": registrar(client, "desarrollador_uno"),
    }
    cambiar_rol("desarrollador_uno", "desarrollador")
    return tokens


def cab(token):
    return {"Authorization": f"Bearer {token}"}


RUTAS_TECNICAS = [
    ("GET", "/ia/configuracion", None),
    ("PUT", "/ia/configuracion", {"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE}),
    ("POST", "/ia/activo", {"activo": True}),
    ("DELETE", "/ia/llave", None),
    ("POST", "/ia/detectar", {"llave": LLAVE}),
    ("POST", "/ia/modelos", {"proveedor": "anthropic", "llave": LLAVE}),
    ("POST", "/ia/probar", {"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE}),
    ("POST", "/ia/llave/probar", None),
]


@pytest.mark.parametrize("metodo,ruta,cuerpo", RUTAS_TECNICAS)
@pytest.mark.parametrize("tipo", ["docente", "admin"])
def test_docente_y_administrador_reciben_403_en_rutas_tecnicas(client, cuentas, tipo, metodo, ruta, cuerpo):
    r = client.request(metodo, ruta, headers=cab(cuentas[tipo]), json=cuerpo)
    assert r.status_code == 403, f"{tipo} no debía acceder a {metodo} {ruta}: {r.status_code} {r.text}"
    assert LLAVE not in r.text


@pytest.mark.parametrize("metodo,ruta,cuerpo", RUTAS_TECNICAS)
def test_sin_sesion_las_rutas_tecnicas_piden_inicio_de_sesion(client, metodo, ruta, cuerpo):
    assert client.request(metodo, ruta, json=cuerpo).status_code == 401


def test_desarrollador_configura_y_la_llave_nunca_vuelve_completa(client, cuentas):
    dev = cuentas["desarrollador"]
    assert client.get("/ia/configuracion", headers=cab(dev)).json()["guardada"] is False

    r = client.put("/ia/configuracion", headers=cab(dev), json={"proveedor": "anthropic", "modelo": "", "llave": LLAVE})
    assert r.status_code == 200, r.text
    assert LLAVE not in r.text
    datos = r.json()
    assert datos["activo"] is True and datos["activa"] is True
    assert datos["modelo"] == "claude-sonnet-5-5"
    assert datos["llave_guardada"] == "sk-ant-…3456"

    assert LLAVE not in client.get("/ia/configuracion", headers=cab(dev)).text


def test_ninguna_otra_respuesta_contiene_la_llave(client, cuentas):
    dev = cuentas["desarrollador"]
    client.put("/ia/configuracion", headers=cab(dev), json={"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE})
    for tipo in ("docente", "admin", "desarrollador"):
        t = cuentas[tipo]
        for ruta in ("/ia/estado", "/auth/me", "/ia/historial", "/ia/planeacion/acciones", "/instituciones/espacios"):
            r = client.get(ruta, headers=cab(t))
            assert r.status_code == 200, f"{tipo} {ruta}: {r.status_code}"
            assert LLAVE not in r.text, f"{tipo} recibió la llave en {ruta}"


def test_la_llave_no_aparece_en_la_auditoria(client, cuentas):
    from app import db as bd
    from app.models import AuditLog

    dev = cuentas["desarrollador"]
    client.put("/ia/configuracion", headers=cab(dev), json={"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE})
    client.delete("/ia/llave", headers=cab(dev))
    sesion = bd.nueva_sesion()
    try:
        textos = [f"{f.accion} {f.detalle}" for f in sesion.query(AuditLog).all()]
    finally:
        sesion.close()
    assert any("ia.configuracion_guardada" in t for t in textos)
    assert not any(LLAVE in t or "llave-de-prueba" in t for t in textos)


def test_estado_para_cuentas_no_desarrolladoras_solo_indica_disponibilidad(client, cuentas):
    dev = cuentas["desarrollador"]
    client.put("/ia/configuracion", headers=cab(dev), json={"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE})
    for tipo in ("docente", "admin"):
        datos = client.get("/ia/estado", headers=cab(cuentas[tipo])).json()
        assert datos == {"configurada": True}, f"{tipo} recibió más datos: {datos}"


def test_docente_usa_la_configuracion_del_servidor_sin_conocer_la_llave(client, cuentas, monkeypatch):
    dev = cuentas["desarrollador"]
    client.put("/ia/configuracion", headers=cab(dev), json={"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE})
    usados = {}

    class Falso:
        nombre = "anthropic"

        def responder(self, mensaje, sistema=None, max_tokens=None):
            return "respuesta de prueba"

    def falso_crear(proveedor, llave, modelo, base_url, timeout, reintentos):
        usados.update(proveedor=proveedor, llave=llave, modelo=modelo)
        return Falso()

    monkeypatch.setattr(provider, "crear_proveedor", falso_crear)
    r = client.post("/ia/chat", headers=cab(cuentas["docente"]), json={"mensaje": "¿Qué es una planeación?"})
    assert r.status_code == 200, r.text
    assert usados == {"proveedor": "anthropic", "llave": LLAVE, "modelo": "claude-sonnet-5-5"}
    assert LLAVE not in r.text


def test_sin_configuracion_el_servicio_aparece_como_no_disponible(client, cuentas):
    datos = client.post("/ia/chat", headers=cab(cuentas["docente"]), json={"mensaje": "Hola"}).json()
    assert datos["estado"] == "ia_no_configurada"
    assert datos["mensaje"] == MENSAJE_NO_DISPONIBLE
    assert client.get("/ia/estado", headers=cab(cuentas["docente"])).json() == {"configurada": False}


def test_desactivar_corta_el_servicio_para_todas_las_cuentas_sin_borrar_la_configuracion(client, cuentas):
    dev = cuentas["desarrollador"]
    client.put("/ia/configuracion", headers=cab(dev), json={"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE})
    r = client.post("/ia/activo", headers=cab(dev), json={"activo": False})
    assert r.status_code == 200 and r.json()["activa"] is False and r.json()["guardada"] is True

    datos = client.post("/ia/chat", headers=cab(cuentas["docente"]), json={"mensaje": "Hola"}).json()
    assert datos["estado"] == "ia_no_configurada" and datos["mensaje"] == MENSAJE_NO_DISPONIBLE
    assert client.get("/ia/estado", headers=cab(cuentas["admin"])).json() == {"configurada": False}

    assert client.post("/ia/activo", headers=cab(dev), json={"activo": True}).json()["activa"] is True


def test_activar_sin_configuracion_se_rechaza(client, cuentas):
    r = client.post("/ia/activo", headers=cab(cuentas["desarrollador"]), json={"activo": True})
    assert r.status_code == 422 and "guarde" in r.json()["detail"].lower()


def test_borrar_la_llave_desactiva_el_servicio_y_conserva_proveedor_y_modelo(client, cuentas):
    dev = cuentas["desarrollador"]
    client.put("/ia/configuracion", headers=cab(dev), json={"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE})
    assert client.delete("/ia/llave", headers=cab(dev)).status_code == 204
    datos = client.get("/ia/configuracion", headers=cab(dev)).json()
    assert datos["activo"] is False and datos["llave_guardada"] is None
    assert datos["proveedor"] == "anthropic" and datos["modelo"] == "claude-sonnet-5-5"


def test_el_rol_desarrollador_no_se_asigna_desde_la_aplicacion(client, cuentas):
    r = client.post("/auth/usuarios", headers=cab(cuentas["admin"]), json={
        "username": "intento_dev", "password": "clave-segura-1", "role": "desarrollador"})
    assert r.status_code == 422
    # El registro público siempre crea docentes, aunque el cuerpo pida otro rol.
    client.post("/auth/registro", json={
        "nombre_completo": "Persona", "correo": "nueva@ejemplo.com", "username": "nueva_persona",
        "password": "clave-segura-1", "password_confirmacion": "clave-segura-1", "acepta_aviso": True,
        "role": "desarrollador"})
    assert client.get("/auth/me", headers=cab(registrar(client, "otra_persona"))).json()["role"] == "docente"


def test_administracion_de_instituciones_la_comparten_administrador_y_desarrollador(client, cuentas):
    assert client.get("/instituciones", headers=cab(cuentas["docente"])).status_code == 403
    assert client.get("/instituciones", headers=cab(cuentas["admin"])).status_code == 200
    assert client.get("/instituciones", headers=cab(cuentas["desarrollador"])).status_code == 200


def test_probar_no_devuelve_la_llave_aunque_el_proveedor_falle(client, cuentas, monkeypatch):
    def falla(*args, **kwargs):
        raise IAError("El servicio de IA respondió con error 429", motivo="cuota", detalle="quota exceeded")

    monkeypatch.setattr("app.routers.ia.probar_conexion", falla)
    r = client.post("/ia/probar", headers=cab(cuentas["desarrollador"]), json={"proveedor": "anthropic", "modelo": "claude-sonnet-5-5", "llave": LLAVE})
    assert r.status_code == 200 and r.json()["motivo"] == "cuota"
    assert LLAVE not in r.text


def test_asignar_rol_desde_el_servidor(client, cuentas, tmp_path):
    import importlib.util

    token = registrar(client, "para_asignar")
    # Se carga el script en este mismo proceso: un subproceso falla en algunos Windows con WinError 10106.
    ruta = RAIZ_BACKEND / "scripts" / "asignar_rol.py"
    especificacion = importlib.util.spec_from_file_location("asignar_rol", ruta)
    script = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(script)
    assert script.main(["asignar_rol.py", "para_asignar", "desarrollador"]) == 0
    assert client.get("/auth/me", headers=cab(token)).json()["role"] == "desarrollador"


def test_migracion_borra_las_llaves_personales_anteriores_con_respaldo(tmp_path):
    from sqlalchemy import create_engine, text

    from app.migracion import migrar

    ruta = tmp_path / "copiloto.db"
    engine = create_engine(f"sqlite:///{ruta.as_posix()}")
    with engine.begin() as conexion:
        conexion.execute(text(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(50), password_hash VARCHAR(255), role VARCHAR(20), "
            "llave_ia VARCHAR(200), ia_proveedor VARCHAR(30), ia_modelo VARCHAR(120), ia_base_url VARCHAR(300))"
        ))
        conexion.execute(text(
            "INSERT INTO users (id, username, password_hash, role, llave_ia, ia_proveedor, ia_modelo) "
            "VALUES (1, 'docente_antiguo', 'x', 'docente', 'sk-ant-llave-en-claro-antigua-123', 'anthropic', 'claude-sonnet-5-5')"
        ))
    respaldo = migrar(engine, ruta, tmp_path)
    assert respaldo is not None and respaldo.exists()
    with engine.connect() as conexion:
        fila = conexion.execute(text("SELECT llave_ia, ia_proveedor, ia_modelo FROM users WHERE id = 1")).one()
    assert fila == (None, None, None)
    assert migrar(engine, ruta, tmp_path) is None  # una segunda ejecución no vuelve a tocar nada
