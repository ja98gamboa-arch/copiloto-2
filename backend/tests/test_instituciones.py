import sqlite3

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


def admin_y_dos_escuelas(client):
    admin = client.post("/auth/registro-inicial", json={"username": "admin01", "password": "clave-segura-1"}).json()["access_token"]
    a = client.post("/instituciones", headers=cabecera(admin), json={"nombre": "Escuela Alfa"}).json()["id"]
    b = client.post("/instituciones", headers=cabecera(admin), json={"nombre": "Escuela Beta"}).json()["id"]
    return admin, a, b


def docente_en(client, admin, institucion, usuario):
    r = client.post(
        "/auth/usuarios",
        headers=cabecera(admin),
        json={"username": usuario, "password": "clave-docente-1", "institucion_id": institucion},
    )
    assert r.status_code == 201, r.text
    return client.post("/auth/login", json={"username": usuario, "password": "clave-docente-1"}).json()["access_token"]


def grupo_en(client, token, institucion, nombre="2A"):
    return client.post(
        "/grupos",
        headers=cabecera(token),
        json={"nombre": nombre, "nivel": "secundaria", "institucion_id": institucion, "horario": "", "recursos": ""},
    )


def test_solo_el_administrador_crea_instituciones(client):
    admin, _, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, None, "docente01")
    r = client.post("/instituciones", headers=cabecera(docente), json={"nombre": "Otra escuela"})
    assert r.status_code == 403


def test_nombre_de_institucion_no_se_repite(client):
    admin, _, _ = admin_y_dos_escuelas(client)
    r = client.post("/instituciones", headers=cabecera(admin), json={"nombre": "Escuela Alfa"})
    assert r.status_code == 409


def test_docente_crea_grupo_solo_en_su_institucion(client):
    admin, alfa, beta = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, alfa, "docente01")

    assert grupo_en(client, docente, alfa).status_code == 201
    r = grupo_en(client, docente, beta)
    assert r.status_code == 403
    assert "pertenece" in r.json()["detail"]


def test_usuario_sin_institucion_no_puede_crear_grupos(client):
    admin, _, _ = admin_y_dos_escuelas(client)
    sin_escuela = docente_en(client, admin, None, "docente02")
    assert grupo_en(client, sin_escuela, 1).status_code == 403


def test_grupo_muestra_su_institucion(client):
    admin, alfa, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, alfa, "docente01")
    gid = grupo_en(client, docente, alfa).json()["id"]
    detalle = client.get(f"/grupos/{gid}", headers=cabecera(docente)).json()
    assert detalle["institucion_id"] == alfa
    assert detalle["institucion_nombre"] == "Escuela Alfa"


def test_editar_grupo_no_lo_mueve_de_institucion(client):
    admin, alfa, beta = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, alfa, "docente01")
    gid = grupo_en(client, docente, alfa).json()["id"]
    r = client.put(
        f"/grupos/{gid}",
        headers=cabecera(docente),
        json={"nombre": "2B", "nivel": "secundaria", "institucion_id": beta, "horario": "", "recursos": ""},
    )
    assert r.status_code == 200
    assert r.json()["institucion_id"] == alfa


def test_mis_instituciones_muestra_el_rol(client):
    admin, alfa, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, alfa, "docente01")
    lista = client.get("/instituciones/mias", headers=cabecera(docente)).json()
    assert lista == [{"id": alfa, "nombre": "Escuela Alfa", "activa": True, "rol": "docente"}]


def test_director_asignado_con_rol_director(client):
    admin, alfa, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, None, "docente01")
    uid = client.get("/auth/me", headers=cabecera(docente)).json()["id"]
    r = client.post(
        f"/instituciones/{alfa}/miembros",
        headers=cabecera(admin),
        json={"user_id": uid, "rol": "director"},
    )
    assert r.status_code == 201
    assert client.get("/instituciones/mias", headers=cabecera(docente)).json()[0]["rol"] == "director"


def test_no_se_puede_quitar_miembro_con_grupos(client):
    admin, alfa, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, alfa, "docente01")
    grupo_en(client, docente, alfa)
    uid = client.get("/auth/me", headers=cabecera(docente)).json()["id"]

    r = client.delete(f"/instituciones/{alfa}/miembros/{uid}", headers=cabecera(admin))
    assert r.status_code == 409


def test_quitar_miembro_sin_grupos(client):
    admin, alfa, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, alfa, "docente01")
    uid = client.get("/auth/me", headers=cabecera(docente)).json()["id"]

    r = client.delete(f"/instituciones/{alfa}/miembros/{uid}", headers=cabecera(admin))
    assert r.status_code == 204
    assert client.get("/instituciones/mias", headers=cabecera(docente)).json() == []


def test_institucion_desactivada_bloquea_grupos_nuevos(client):
    admin, alfa, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, alfa, "docente01")
    r = client.put(
        f"/instituciones/{alfa}",
        headers=cabecera(admin),
        json={"nombre": "Escuela Alfa", "activa": False},
    )
    assert r.status_code == 200
    assert grupo_en(client, docente, alfa).status_code == 403


def test_alta_de_usuario_con_institucion_inexistente(client):
    admin, _, _ = admin_y_dos_escuelas(client)
    r = client.post(
        "/auth/usuarios",
        headers=cabecera(admin),
        json={"username": "docente09", "password": "clave-docente-1", "institucion_id": 999},
    )
    assert r.status_code == 422


def test_base_de_version_anterior_detiene_el_arranque(tmp_path, monkeypatch):
    """Una base sin institucion_id en groups no se migra sola: el backend pide respaldarla y reemplazarla."""
    db = tmp_path / "copiloto.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE groups (id INTEGER PRIMARY KEY, owner_id INTEGER, nombre TEXT)")
    con.commit()
    con.close()

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("JWT_SECRET", "secreto-de-prueba-con-suficiente-longitud-123")
    from app.config import get_settings
    from app.db import init_db

    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="versión anterior"):
        init_db()
    get_settings.cache_clear()
