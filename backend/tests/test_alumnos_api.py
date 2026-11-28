import io

import openpyxl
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


def sesion(client, usuario="docente01", clave="clave-docente-1"):
    """Crea un admin, una institución y un docente asignado a ella. Devuelve el token del docente."""
    admin = client.post("/auth/registro-inicial", json={"username": "admin01", "password": "clave-segura-1"}).json()["access_token"]
    inst = client.post("/instituciones", headers=cabecera(admin), json={"nombre": f"Escuela de {usuario}"}).json()["id"]
    client.post(
        "/auth/usuarios",
        headers=cabecera(admin),
        json={"username": usuario, "password": clave, "institucion_id": inst},
    )
    return client.post("/auth/login", json={"username": usuario, "password": clave}).json()["access_token"]


def crear_grupo(client, token, nombre="2A"):
    r = client.post(
        "/grupos",
        headers=cabecera(token),
        json={"nombre": nombre, "nivel": "secundaria", "institucion_id": institucion_de(client, token), "horario": "", "recursos": ""},
    )
    assert r.status_code == 201
    return r.json()["id"]


def alumno(client, token, gid, nombre="Ana", apellidos="López", matricula=""):
    return client.post(
        f"/grupos/{gid}/alumnos",
        headers=cabecera(token),
        json={"nombre": nombre, "apellidos": apellidos, "matricula": matricula},
    )


def subir(client, token, gid, nombre_archivo, contenido, **campos):
    return client.post(
        f"/grupos/{gid}/alumnos/importar",
        headers=cabecera(token),
        files={"archivo": (nombre_archivo, contenido)},
        data=campos,
    )


def csv_bytes(texto):
    return texto.encode("utf-8")


def test_alta_edicion_baja_y_listado(client):
    token = sesion(client)
    gid = crear_grupo(client, token)

    r = alumno(client, token, gid, matricula="A001")
    assert r.status_code == 201
    aid = r.json()["id"]

    lista = client.get(f"/grupos/{gid}/alumnos", headers=cabecera(token)).json()
    assert [a["nombre"] for a in lista] == ["Ana"]

    r = client.put(
        f"/alumnos/{aid}",
        headers=cabecera(token),
        json={"nombre": "Ana", "apellidos": "López Ruiz", "matricula": "A001", "activo": False},
    )
    assert r.json()["apellidos"] == "López Ruiz" and r.json()["activo"] is False

    detalle = client.get(f"/grupos/{gid}", headers=cabecera(token)).json()
    assert detalle["numero_alumnos"] == 0
    assert detalle["resumen"]["alumnos"] == 0


def test_numero_de_alumnos_sigue_a_los_activos(client):
    token = sesion(client)
    gid = crear_grupo(client, token)
    alumno(client, token, gid, nombre="Ana", apellidos="López")
    alumno(client, token, gid, nombre="Luis", apellidos="Pérez")
    detalle = client.get(f"/grupos/{gid}", headers=cabecera(token)).json()
    assert detalle["numero_alumnos"] == 2


def test_eliminar_alumno(client):
    token = sesion(client)
    gid = crear_grupo(client, token)
    aid = alumno(client, token, gid).json()["id"]
    assert client.delete(f"/alumnos/{aid}", headers=cabecera(token)).status_code == 204
    assert client.get(f"/grupos/{gid}/alumnos", headers=cabecera(token)).json() == []


def test_otro_docente_no_ve_ni_modifica_alumnos(client):
    token = sesion(client)
    gid = crear_grupo(client, token)
    aid = alumno(client, token, gid).json()["id"]

    admin = client.post("/auth/login", json={"username": "admin01", "password": "clave-segura-1"}).json()["access_token"]
    assert client.get(f"/grupos/{gid}/alumnos", headers=cabecera(admin)).status_code == 404
    assert client.put(
        f"/alumnos/{aid}", headers=cabecera(admin),
        json={"nombre": "X", "apellidos": "Y", "matricula": "", "activo": True},
    ).status_code == 404


def test_validacion_de_datos_del_alumno(client):
    token = sesion(client)
    gid = crear_grupo(client, token)
    r = client.post(f"/grupos/{gid}/alumnos", headers=cabecera(token), json={"nombre": "", "apellidos": "López"})
    assert r.status_code == 422


def test_descarga_plantillas(client):
    token = sesion(client)
    r = client.get("/alumnos/plantilla/xlsx", headers=cabecera(token))
    assert r.status_code == 200
    assert "spreadsheetml" in r.headers["content-type"]
    assert "plantilla_alumnos.xlsx" in r.headers["content-disposition"]

    r = client.get("/alumnos/plantilla/csv", headers=cabecera(token))
    assert r.status_code == 200 and "text/csv" in r.headers["content-type"]


def test_vista_previa_sin_mapeo_devuelve_columnas_y_sugerencia(client):
    token = sesion(client)
    gid = crear_grupo(client, token)
    r = subir(client, token, gid, "lista.csv", csv_bytes("Nombre,Apellidos,Matrícula\nAna,López,A001\n"), modo="previa")
    assert r.status_code == 200
    assert r.json()["columnas"] == ["Nombre", "Apellidos", "Matrícula"]
    assert r.json()["sugerido"]["nombre"] == "Nombre"
    # Como las columnas se reconocen solas, la vista previa ya analiza el archivo.
    assert len(r.json()["filas"]) == 1
    assert r.json()["resumen"]["nuevas"] == 1


def test_vista_previa_pide_mapeo_si_no_reconoce_columnas(client):
    token = sesion(client)
    gid = crear_grupo(client, token)
    r = subir(client, token, gid, "lista.csv", csv_bytes("Alumno,Ape\nAna,López\n"), modo="previa")
    assert r.json()["columnas"] == ["Alumno", "Ape"]
    assert r.json()["filas"] == [] and r.json()["resumen"] is None


def test_vista_previa_con_mapeo_marca_errores_y_duplicados(client):
    import json

    token = sesion(client)
    gid = crear_grupo(client, token)
    alumno(client, token, gid, nombre="Ana", apellidos="López", matricula="A001")

    contenido = csv_bytes(
        "Alumno,Ape,Clave\n"
        "Ana,López,A001\n"       # duplicado del grupo
        ",Gómez,B002\n"          # falta nombre
        "Luis,Pérez,C003\n"
        "Luis,Pérez,C004\n"      # duplicado dentro del archivo
    )
    mapeo = json.dumps({"nombre": "Alumno", "apellidos": "Ape", "matricula": "Clave"})
    r = subir(client, token, gid, "lista.csv", contenido, modo="previa", mapeo=mapeo)
    datos = r.json()
    assert r.status_code == 200
    assert datos["resumen"] == {
        "filas": 4,
        "nuevas": 1,
        "con_errores": 1,
        "duplicadas_grupo": 1,
        "duplicadas_archivo": 1,
    }


def test_confirmar_omite_duplicados_y_guarda_nuevos(client):
    import json

    token = sesion(client)
    gid = crear_grupo(client, token)
    alumno(client, token, gid, nombre="Ana", apellidos="López", matricula="A001")

    contenido = csv_bytes("Nombre,Apellidos,Matrícula\nAna,López,A001\nLuis,Pérez,C003\n")
    mapeo = json.dumps({"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"})
    r = subir(client, token, gid, "lista.csv", contenido, modo="confirmar", mapeo=mapeo, duplicados="omitir")
    assert r.json() == {"creados": 1, "actualizados": 0, "omitidos": 1, "con_errores": 0}

    detalle = client.get(f"/grupos/{gid}", headers=cabecera(token)).json()
    assert detalle["numero_alumnos"] == 2


def test_confirmar_actualiza_duplicados_si_se_elige(client):
    import json

    token = sesion(client)
    gid = crear_grupo(client, token)
    aid = alumno(client, token, gid, nombre="Ana", apellidos="López", matricula="A001").json()["id"]

    contenido = csv_bytes("Nombre,Apellidos,Matrícula\nAna,López Ruiz,A001\n")
    mapeo = json.dumps({"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"})
    r = subir(client, token, gid, "lista.csv", contenido, modo="confirmar", mapeo=mapeo, duplicados="actualizar")
    assert r.json()["actualizados"] == 1

    lista = client.get(f"/grupos/{gid}/alumnos", headers=cabecera(token)).json()
    assert lista[0]["id"] == aid and lista[0]["apellidos"] == "López Ruiz"


def test_importar_xlsx(client):
    import json

    token = sesion(client)
    gid = crear_grupo(client, token)
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.append(["Nombre", "Apellidos", "Matrícula"])
    hoja.append(["Sofía", "Ramírez", 555])
    salida = io.BytesIO()
    libro.save(salida)

    mapeo = json.dumps({"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"})
    r = subir(
        client, token, gid, "lista.xlsx", salida.getvalue(),
        modo="confirmar", mapeo=mapeo, duplicados="omitir",
    )
    assert r.json()["creados"] == 1
    lista = client.get(f"/grupos/{gid}/alumnos", headers=cabecera(token)).json()
    assert lista[0]["matricula"] == "555"


def test_archivo_invalido_responde_422(client):
    token = sesion(client)
    gid = crear_grupo(client, token)
    r = subir(client, token, gid, "lista.txt", b"nada", modo="previa")
    assert r.status_code == 422
    assert "Formato no permitido" in r.json()["detail"]
