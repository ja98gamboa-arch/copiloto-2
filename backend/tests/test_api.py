import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("JWT_SECRET", "secreto-de-prueba-con-suficiente-longitud-123")
    monkeypatch.setenv("AI_PROVIDER", "none")
    from app.config import get_settings

    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as cliente:
        yield cliente
    get_settings.cache_clear()


def cabecera(token):
    return {"Authorization": f"Bearer {token}"}


def registrar_admin(client):
    r = client.post("/auth/registro-inicial", json={"username": "admin01", "password": "clave-segura-1"})
    assert r.status_code == 201
    return r.json()["access_token"]


def crear_docente(client, admin_token, usuario="docente01", clave="clave-docente-1"):
    inst = client.post("/instituciones", headers=cabecera(admin_token), json={"nombre": f"Escuela de {usuario}"}).json()["id"]
    r = client.post(
        "/auth/usuarios",
        headers=cabecera(admin_token),
        json={"username": usuario, "password": clave, "institucion_id": inst},
    )
    assert r.status_code == 201
    login = client.post("/auth/login", json={"username": usuario, "password": clave})
    return login.json()["access_token"]


def test_estado_registro_y_sesion(client):
    assert client.get("/auth/estado").json() == {"inicializado": False}
    token = registrar_admin(client)
    assert client.get("/auth/estado").json()["inicializado"] is True
    assert client.get("/auth/me", headers=cabecera(token)).json()["role"] == "admin"


def test_registro_inicial_solo_una_vez(client):
    registrar_admin(client)
    r = client.post("/auth/registro-inicial", json={"username": "otro_user", "password": "clave-segura-2"})
    assert r.status_code == 409


def test_login_con_clave_incorrecta(client):
    registrar_admin(client)
    r = client.post("/auth/login", json={"username": "admin01", "password": "clave-mala-123"})
    assert r.status_code == 401


def test_docente_no_puede_crear_usuarios(client):
    admin = registrar_admin(client)
    docente = crear_docente(client, admin)
    r = client.post("/auth/usuarios", headers=cabecera(docente), json={"username": "otro_doc", "password": "clave-otro-1"})
    assert r.status_code == 403


def test_grupos_crud_y_aislamiento_por_docente(client):
    admin = registrar_admin(client)
    docente = crear_docente(client, admin)
    inst = client.get("/instituciones/mias", headers=cabecera(docente)).json()[0]["id"]
    grupo = {"nombre": "2°A", "nivel": "secundaria", "institucion_id": inst, "horario": "7:00-8:00", "numero_alumnos": 30, "recursos": "Proyector"}

    r = client.post("/grupos", headers=cabecera(docente), json=grupo)
    assert r.status_code == 201
    gid = r.json()["id"]

    assert len(client.get("/grupos", headers=cabecera(docente)).json()) == 1
    assert client.get("/grupos", headers=cabecera(admin)).json() == []

    # El número de alumnos sale de la lista real, no del formulario: sin alumnos registrados es 0.
    r = client.put(f"/grupos/{gid}", headers=cabecera(docente), json={**grupo, "numero_alumnos": 28})
    assert r.json()["numero_alumnos"] == 0

    assert client.put(f"/grupos/{gid}", headers=cabecera(admin), json=grupo).status_code == 404
    assert client.delete(f"/grupos/{gid}", headers=cabecera(docente)).status_code == 204


def test_ia_sin_llave_responde_estado_claro(client):
    admin = registrar_admin(client)
    r = client.post("/ia/chat", headers=cabecera(admin), json={"mensaje": "Hola"})
    assert r.json()["estado"] == "ia_no_configurada"
    assert client.get("/ia/estado", headers=cabecera(admin)).json()["configurada"] is False


def test_rutas_protegidas_sin_sesion(client):
    assert client.get("/grupos").status_code == 401
    assert client.post("/ia/chat", json={"mensaje": "hola"}).status_code == 401
