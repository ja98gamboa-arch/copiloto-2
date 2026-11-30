import pytest

from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401


@pytest.fixture
def ctx(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    otro = docente_en(client, admin, escuela, "docente02")
    return {"client": client, "docente": docente, "otro": otro, "grupo": grupo, "escuela": escuela}


def alumno(c, nombre, apellidos, grupo_id=None, token=None):
    r = c["client"].post(
        f"/grupos/{grupo_id or c['grupo']}/alumnos",
        headers=cabecera(token or c["docente"]),
        json={"nombre": nombre, "apellidos": apellidos},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def abrir(c, fecha="2026-11-02", grupo_id=None, token=None):
    return c["client"].post(
        f"/grupos/{grupo_id or c['grupo']}/sesiones",
        headers=cabecera(token or c["docente"]),
        json={"fecha": fecha},
    )


def test_pase_de_lista_por_defecto_y_guardado(ctx):
    ana = alumno(ctx, "Ana", "López")
    luis = alumno(ctx, "Luis", "Pérez")
    sesion = abrir(ctx).json()
    assert sesion["fecha"] == "2026-11-02"
    assert {r["estado"] for r in sesion["registros"]} == {"asistencia"}

    r = ctx["client"].put(
        f"/sesiones/{sesion['id']}",
        headers=cabecera(ctx["docente"]),
        json={"registros": [{"alumno_id": ana, "estado": "falta"}, {"alumno_id": luis, "estado": "retardo"}]},
    )
    assert r.status_code == 200, r.text
    estados = {x["alumno_id"]: x["estado"] for x in r.json()["registros"]}
    assert estados == {ana: "falta", luis: "retardo"}
    assert r.json()["conteo"] == {"asistencia": 0, "falta": 1, "retardo": 1, "justificante": 0}


def test_abrir_la_misma_fecha_devuelve_la_misma_sesion(ctx):
    primera = abrir(ctx).json()
    segunda = abrir(ctx).json()
    assert primera["id"] == segunda["id"]
    assert len(ctx["client"].get(f"/grupos/{ctx['grupo']}/sesiones", headers=cabecera(ctx["docente"])).json()) == 1


def test_resumen_suma_estados_de_todas_las_sesiones(ctx):
    ana = alumno(ctx, "Ana", "López")
    s1 = abrir(ctx, "2026-11-02").json()
    s2 = abrir(ctx, "2026-11-03").json()
    ctx["client"].put(f"/sesiones/{s1['id']}", headers=cabecera(ctx["docente"]),
                      json={"registros": [{"alumno_id": ana, "estado": "falta"}]})
    ctx["client"].put(f"/sesiones/{s2['id']}", headers=cabecera(ctx["docente"]),
                      json={"registros": [{"alumno_id": ana, "estado": "justificante"}]})
    r = ctx["client"].get(f"/grupos/{ctx['grupo']}/asistencia/resumen", headers=cabecera(ctx["docente"]))
    assert r.status_code == 200
    datos = r.json()
    assert datos["sesiones"] == 2
    fila = datos["alumnos"][0]
    assert fila["alumno_id"] == ana
    assert (fila["falta"], fila["justificante"], fila["asistencia"], fila["retardo"]) == (1, 1, 0, 0)


def test_no_permite_ver_ni_cambiar_sesion_de_otro_docente(ctx):
    sesion = abrir(ctx).json()
    ajena = ctx["client"].get(f"/sesiones/{sesion['id']}", headers=cabecera(ctx["otro"]))
    assert ajena.status_code == 404
    cambio = ctx["client"].put(f"/sesiones/{sesion['id']}", headers=cabecera(ctx["otro"]), json={"registros": []})
    assert cambio.status_code == 404
    borrado = ctx["client"].delete(f"/sesiones/{sesion['id']}", headers=cabecera(ctx["otro"]))
    assert borrado.status_code == 404


def test_rechaza_alumno_de_otro_grupo(ctx):
    sesion = abrir(ctx).json()
    segundo = grupo_en(ctx["client"], ctx["docente"], ctx["escuela"], nombre="3B").json()["id"]
    ajeno = alumno(ctx, "Carla", "Ruiz", grupo_id=segundo)
    r = ctx["client"].put(
        f"/sesiones/{sesion['id']}",
        headers=cabecera(ctx["docente"]),
        json={"registros": [{"alumno_id": ajeno, "estado": "falta"}]},
    )
    assert r.status_code == 422


def test_rechaza_estado_que_no_existe(ctx):
    ana = alumno(ctx, "Ana", "López")
    sesion = abrir(ctx).json()
    r = ctx["client"].put(
        f"/sesiones/{sesion['id']}",
        headers=cabecera(ctx["docente"]),
        json={"registros": [{"alumno_id": ana, "estado": "tarde"}]},
    )
    assert r.status_code == 422


def test_eliminar_grupo_borra_sus_sesiones(ctx):
    ana = alumno(ctx, "Ana", "López")
    sesion = abrir(ctx).json()
    ctx["client"].put(f"/sesiones/{sesion['id']}", headers=cabecera(ctx["docente"]),
                      json={"registros": [{"alumno_id": ana, "estado": "falta"}]})
    r = ctx["client"].delete(f"/grupos/{ctx['grupo']}", headers=cabecera(ctx["docente"]))
    assert r.status_code == 204
    assert ctx["client"].get(f"/sesiones/{sesion['id']}", headers=cabecera(ctx["docente"])).status_code == 404
