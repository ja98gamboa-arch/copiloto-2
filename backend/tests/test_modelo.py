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


def sesion_admin(client):
    r = client.post("/auth/registro-inicial", json={"username": "admin01", "password": "clave-segura-1"})
    assert r.status_code == 201
    token = r.json()["access_token"]
    inst = client.post("/instituciones", headers=cabecera(token), json={"nombre": "Escuela Prueba"}).json()["id"]
    client.post(
        f"/instituciones/{inst}/miembros",
        headers=cabecera(token),
        json={"user_id": r.json()["usuario"]["id"], "rol": "docente"},
    )
    return token


def institucion_de(client, token):
    return client.get("/instituciones/mias", headers=cabecera(token)).json()[0]["id"]


def crear_grupo(client, token, nombre="2A"):
    r = client.post(
        "/grupos",
        headers=cabecera(token),
        json={"nombre": nombre, "nivel": "secundaria", "institucion_id": institucion_de(client, token), "horario": "", "numero_alumnos": 0, "recursos": ""},
    )
    assert r.status_code == 201
    return r.json()["id"]


def test_detalle_grupo_sin_datos_tiene_resumen_en_cero(client):
    token = sesion_admin(client)
    gid = crear_grupo(client, token)
    r = client.get(f"/grupos/{gid}", headers=cabecera(token))
    assert r.status_code == 200
    assert r.json()["nombre"] == "2A"
    assert r.json()["resumen"] == {"alumnos": 0, "actividades": 0, "evaluaciones": 0}


def test_resumen_cuenta_solo_alumnos_activos(client):
    from app.db import _session_factory
    from app.models import Alumno

    token = sesion_admin(client)
    gid = crear_grupo(client, token)
    with _session_factory() as db:
        db.add_all(
            [
                Alumno(group_id=gid, nombre="Ana", apellidos="López", activo=True),
                Alumno(group_id=gid, nombre="Luis", apellidos="Pérez", activo=False),
            ]
        )
        db.commit()
    r = client.get(f"/grupos/{gid}", headers=cabecera(token))
    assert r.json()["resumen"]["alumnos"] == 1


def test_eliminar_grupo_borra_alumnos_actividades_y_evaluaciones(client):
    from app.db import _session_factory
    from app.models import Actividad, Alumno, Evaluacion

    token = sesion_admin(client)
    gid = crear_grupo(client, token)
    with _session_factory() as db:
        db.add(Alumno(group_id=gid, nombre="Ana", apellidos="López"))
        db.add(Actividad(group_id=gid, nombre="Tarea 1"))
        db.add(Evaluacion(group_id=gid, nombre="Parcial 1"))
        db.commit()

    r = client.delete(f"/grupos/{gid}", headers=cabecera(token))
    assert r.status_code == 204

    with _session_factory() as db:
        assert db.query(Alumno).count() == 0
        assert db.query(Actividad).count() == 0
        assert db.query(Evaluacion).count() == 0
