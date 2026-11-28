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


def institucion_de(client, token):
    return client.get("/instituciones/mias", headers=cabecera(token)).json()[0]["id"]


def sesion(client):
    admin = client.post("/auth/registro-inicial", json={"username": "admin01", "password": "clave-segura-1"}).json()["access_token"]
    inst = client.post("/instituciones", headers=cabecera(admin), json={"nombre": "Escuela Prueba"}).json()["id"]
    client.post(
        "/auth/usuarios",
        headers=cabecera(admin),
        json={"username": "docente01", "password": "clave-docente-1", "institucion_id": inst},
    )
    docente = client.post("/auth/login", json={"username": "docente01", "password": "clave-docente-1"}).json()["access_token"]
    return admin, docente


def grupo(client, token, nombre="2A"):
    r = client.post("/grupos", headers=cabecera(token), json={"nombre": nombre, "nivel": "secundaria", "institucion_id": institucion_de(client, token), "horario": "", "recursos": ""})
    return r.json()["id"]


def alumno(client, token, gid, nombre="Ana", apellidos="López"):
    r = client.post(f"/grupos/{gid}/alumnos", headers=cabecera(token), json={"nombre": nombre, "apellidos": apellidos, "matricula": ""})
    return r.json()["id"]


def actividad(client, token, gid, nombre="Tarea 1", maxima=10, fecha=None):
    r = client.post(
        f"/grupos/{gid}/actividades",
        headers=cabecera(token),
        json={"nombre": nombre, "tipo": "tarea", "fecha_limite": fecha, "puntuacion_maxima": maxima},
    )
    assert r.status_code == 201
    return r.json()["id"]


def evaluacion(client, token, gid, nombre="Parcial 1", maxima=10, fecha=None):
    r = client.post(
        f"/grupos/{gid}/evaluaciones",
        headers=cabecera(token),
        json={"nombre": nombre, "fecha": fecha, "puntuacion_maxima": maxima},
    )
    assert r.status_code == 201
    return r.json()["id"]


def calificar(client, token, alumno_id, tipo, item_id, valor, observacion=""):
    return client.put(
        "/calificaciones",
        headers=cabecera(token),
        json={"alumno_id": alumno_id, "tipo": tipo, "item_id": item_id, "valor": valor, "observacion": observacion},
    )


def test_crea_y_lista_actividades_y_evaluaciones_ordenadas_por_fecha(client):
    _, token = sesion(client)
    gid = grupo(client, token)
    actividad(client, token, gid, nombre="Tarea tardía", fecha="2026-12-20")
    actividad(client, token, gid, nombre="Tarea temprana", fecha="2026-11-30")
    actividad(client, token, gid, nombre="Sin fecha")
    nombres = [a["nombre"] for a in client.get(f"/grupos/{gid}/actividades", headers=cabecera(token)).json()]
    assert nombres == ["Tarea temprana", "Tarea tardía", "Sin fecha"]

    evaluacion(client, token, gid)
    assert len(client.get(f"/grupos/{gid}/evaluaciones", headers=cabecera(token)).json()) == 1


def test_guarda_calificacion_y_rechaza_valores_mayores_al_maximo(client):
    _, token = sesion(client)
    gid = grupo(client, token)
    aid = alumno(client, token, gid)
    tid = actividad(client, token, gid, maxima=10)

    assert calificar(client, token, aid, "actividad", tid, 8.5).status_code == 200
    r = calificar(client, token, aid, "actividad", tid, 11)
    assert r.status_code == 422
    assert "no puede ser mayor a 10" in r.json()["detail"]


def test_vacia_la_calificacion_al_enviar_valor_nulo(client):
    _, token = sesion(client)
    gid = grupo(client, token)
    aid = alumno(client, token, gid)
    tid = actividad(client, token, gid)
    calificar(client, token, aid, "actividad", tid, 7)
    calificar(client, token, aid, "actividad", tid, None)
    matriz = client.get(f"/grupos/{gid}/calificaciones", headers=cabecera(token)).json()
    assert matriz["alumnos"][0]["celdas"] == {}
    assert matriz["alumnos"][0]["promedio"] is None


def test_promedio_se_calcula_sobre_diez(client):
    _, token = sesion(client)
    gid = grupo(client, token)
    aid = alumno(client, token, gid)
    tarea = actividad(client, token, gid, maxima=20)  # 15 de 20 = 7.5 sobre 10
    examen = evaluacion(client, token, gid, maxima=10)  # 9 de 10 = 9.0 sobre 10
    calificar(client, token, aid, "actividad", tarea, 15)
    calificar(client, token, aid, "evaluacion", examen, 9)

    matriz = client.get(f"/grupos/{gid}/calificaciones", headers=cabecera(token)).json()
    assert matriz["alumnos"][0]["promedio"] == 8.3  # (7.5 + 9.0) / 2 = 8.25, redondeado a 8.3

    historial = client.get(f"/alumnos/{aid}/historial", headers=cabecera(token)).json()
    assert historial["promedio_actividades"] == 7.5
    assert historial["promedio_evaluaciones"] == 9.0
    assert len(historial["calificaciones"]) == 2


def test_no_permite_calificar_alumno_de_otro_grupo(client):
    _, token = sesion(client)
    grupo_a = grupo(client, token, "2A")
    grupo_b = grupo(client, token, "2B")
    aid = alumno(client, token, grupo_a)
    tid = actividad(client, token, grupo_b)
    r = calificar(client, token, aid, "actividad", tid, 8)
    assert r.status_code == 422
    assert "mismo grupo" in r.json()["detail"]


def test_otro_docente_no_puede_calificar(client):
    admin, token = sesion(client)
    gid = grupo(client, token)
    aid = alumno(client, token, gid)
    tid = actividad(client, token, gid)
    r = calificar(client, admin, aid, "actividad", tid, 9)
    assert r.status_code == 404


def test_no_permite_eliminar_alumno_con_calificaciones(client):
    _, token = sesion(client)
    gid = grupo(client, token)
    aid = alumno(client, token, gid)
    tid = actividad(client, token, gid)
    calificar(client, token, aid, "actividad", tid, 6)

    r = client.delete(f"/alumnos/{aid}", headers=cabecera(token))
    assert r.status_code == 409
    assert "de baja" in r.json()["detail"]

    otro = alumno(client, token, gid, nombre="Luis", apellidos="Pérez")
    assert client.delete(f"/alumnos/{otro}", headers=cabecera(token)).status_code == 204


def test_eliminar_actividad_borra_sus_calificaciones(client):
    _, token = sesion(client)
    gid = grupo(client, token)
    aid = alumno(client, token, gid)
    tid = actividad(client, token, gid)
    calificar(client, token, aid, "actividad", tid, 6)

    assert client.delete(f"/actividades/{tid}", headers=cabecera(token)).status_code == 204
    historial = client.get(f"/alumnos/{aid}/historial", headers=cabecera(token)).json()
    assert historial["calificaciones"] == []
    assert historial["promedio"] is None


def test_matriz_incluye_observacion_y_promedio_por_alumno(client):
    _, token = sesion(client)
    gid = grupo(client, token)
    aid = alumno(client, token, gid)
    tid = actividad(client, token, gid)
    calificar(client, token, aid, "actividad", tid, 10, observacion="Muy buen trabajo")

    matriz = client.get(f"/grupos/{gid}/calificaciones", headers=cabecera(token)).json()
    celda = matriz["alumnos"][0]["celdas"][f"actividad-{tid}"]
    assert celda == {"valor": 10.0, "observacion": "Muy buen trabajo"}
    assert matriz["alumnos"][0]["promedio"] == 10.0
