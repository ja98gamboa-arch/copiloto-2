from datetime import date

from app.dosificacion import cuotas_de_sesiones, dosificar, fechas_de_clase
from tests.test_instituciones import cabecera, client  # noqa: F401
from tests.test_planeaciones import _datos, _preparar


# Pruebas puras del cálculo. 2026-09-07 es lunes.

def test_fechas_de_clase_solo_cae_en_dias_de_clase():
    fechas = fechas_de_clase(date(2026, 9, 7), date(2026, 9, 18), [0, 2], set())
    assert fechas == [date(2026, 9, 7), date(2026, 9, 9), date(2026, 9, 14), date(2026, 9, 16)]


def test_fechas_de_clase_quita_los_dias_perdidos():
    fechas = fechas_de_clase(date(2026, 9, 7), date(2026, 9, 18), [0, 2], {date(2026, 9, 9)})
    assert date(2026, 9, 9) not in fechas
    assert len(fechas) == 3


def test_cuotas_reparten_el_total_entre_los_temas():
    assert cuotas_de_sesiones(["a", "b"], 4) == [2, 2]
    assert cuotas_de_sesiones(["a", "b"], 5) == [3, 2]
    assert cuotas_de_sesiones(["a", "b"], None) == [1, 1]
    assert cuotas_de_sesiones([], 4) == []


def test_dosificar_marca_los_temas_que_no_caben_en_el_periodo():
    fechas = [date(2026, 9, 7), date(2026, 9, 14), date(2026, 9, 16)]
    temas, faltan = dosificar(["Fracciones", "Decimales"], 4, fechas)
    assert temas[0].fuera_de_periodo is False
    assert temas[1].fuera_de_periodo is True
    assert temas[1].inicio == date(2026, 9, 16)
    assert faltan == 1


# Flujo completo con la API.

def _grupo_con_planeacion(client):
    _, _, docente, otro, grupo = _preparar(client)
    datos = _datos(grupo, temas=["Fracciones", "Decimales"], duracion_sesiones=4)
    pid = client.post("/planeaciones", headers=cabecera(docente), json=datos).json()["id"]
    return docente, otro, grupo, pid


def test_dosificacion_recalcula_al_marcar_un_dia_perdido(client):
    docente, _, grupo, pid = _grupo_con_planeacion(client)
    r = client.put(f"/grupos/{grupo}/dias-clase", headers=cabecera(docente), json={"dias": [0, 2]})
    assert r.status_code == 200, r.text

    antes = client.get(f"/grupos/{grupo}/dosificacion", headers=cabecera(docente)).json()
    plan = antes["planeaciones"][0]
    assert plan["sesiones_disponibles"] == 4
    assert plan["temas"][0]["inicio"] == "2026-09-07"
    assert plan["temas"][1]["fin"] == "2026-09-16"

    sesion = client.post(f"/grupos/{grupo}/sesiones", headers=cabecera(docente), json={"fecha": "2026-09-09"}).json()
    r = client.put(f"/sesiones/{sesion['id']}/suspension", headers=cabecera(docente), json={"suspendida": True})
    assert r.status_code == 200, r.text

    despues = client.get(f"/grupos/{grupo}/dosificacion", headers=cabecera(docente)).json()
    plan = despues["planeaciones"][0]
    assert despues["dias_perdidos"] == ["2026-09-09"]
    assert plan["sesiones_disponibles"] == 3
    assert plan["faltan"] == 1
    assert plan["temas"][1]["fuera_de_periodo"] is True


def test_dosificacion_avisa_si_falta_configurar_algo(client):
    docente, _, grupo, _ = _grupo_con_planeacion(client)
    plan = client.get(f"/grupos/{grupo}/dosificacion", headers=cabecera(docente)).json()["planeaciones"][0]
    assert "días de clase" in plan["pendiente"]


def test_dosificacion_no_muestra_planeaciones_de_otro_docente(client):
    docente, otro, grupo, _ = _grupo_con_planeacion(client)
    r = client.get(f"/grupos/{grupo}/dosificacion", headers=cabecera(otro))
    assert r.status_code == 404


def test_rechaza_dias_fuera_de_rango(client):
    docente, _, grupo, _ = _grupo_con_planeacion(client)
    r = client.put(f"/grupos/{grupo}/dias-clase", headers=cabecera(docente), json={"dias": [7]})
    assert r.status_code == 422


def test_no_se_pasa_lista_en_clase_suspendida(client):
    docente, _, grupo, _ = _grupo_con_planeacion(client)
    sesion = client.post(f"/grupos/{grupo}/sesiones", headers=cabecera(docente), json={"fecha": "2026-09-09"}).json()
    client.put(f"/sesiones/{sesion['id']}/suspension", headers=cabecera(docente), json={"suspendida": True})
    r = client.put(f"/sesiones/{sesion['id']}", headers=cabecera(docente), json={"registros": []})
    assert r.status_code == 422
