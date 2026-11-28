import pytest

from app.ai.provider import IAError
from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401
from tests.test_planeaciones import _datos


class ProveedorFalso:
    nombre = "falso"

    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.mensajes = []

    def responder(self, mensaje, sistema=None, max_tokens=None):
        self.mensajes.append(mensaje)
        return self.respuesta


@pytest.fixture
def planeacion(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    return {"client": client, "docente": docente, "pid": pid, "admin": admin, "escuela": escuela}


def obtener(d, modo):
    return d["client"].get(f"/planeaciones/{d['pid']}/documento", params={"modo": modo}, headers=cabecera(d["docente"]))


def seccion(cuerpo, clave):
    return next(s for s in cuerpo["secciones"] if s["clave"] == clave)


def test_modo_manual_redacta_con_los_datos_del_docente(planeacion, monkeypatch):
    monkeypatch.setattr("app.redaccion.obtener_proveedor", lambda *_, **__: pytest.fail("no debe llamar a la IA"))
    r = obtener(planeacion, "manual")
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["modo"] == "manual" and cuerpo["aviso"] == ""
    intro = seccion(cuerpo, "introduccion")["parrafos"][0]
    assert "Matemáticas" in intro and "2A" in intro
    assert "Pendiente" not in intro


def test_faltantes_se_marcan_como_pendientes(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    datos = _datos(grupo)
    datos["proposito"] = ""
    datos["recursos"] = []
    pid = client.post("/planeaciones", headers=cabecera(docente), json=datos).json()["id"]
    r = client.get(f"/planeaciones/{pid}/documento", params={"modo": "manual"}, headers=cabecera(docente))
    cuerpo = r.json()
    assert "propósito educativo" in seccion(cuerpo, "proposito")["pendientes"]
    assert "recursos y materiales" in seccion(cuerpo, "recursos")["pendientes"]


def test_modo_ia_usa_la_redaccion_si_el_formato_es_valido(planeacion, monkeypatch):
    respuesta = '{"secciones": [{"clave": "proposito", "parrafos": ["Propósito redactado de forma formal."], "items": []}]}'
    proveedor = ProveedorFalso(respuesta)
    monkeypatch.setattr("app.redaccion.obtener_proveedor", lambda *_, **__: proveedor)
    cuerpo = obtener(planeacion, "ia").json()
    assert cuerpo["modo"] == "ia" and cuerpo["aviso"]
    assert seccion(cuerpo, "proposito")["parrafos"] == ["Propósito redactado de forma formal."]
    assert "Matemáticas" in proveedor.mensajes[0]


def test_modo_ia_no_cambia_la_tabla_de_actividades(planeacion, monkeypatch):
    respuesta = '{"secciones": [{"clave": "actividades", "parrafos": ["Texto inventado"], "items": ["Inventado"]}]}'
    monkeypatch.setattr("app.redaccion.obtener_proveedor", lambda *_, **__: ProveedorFalso(respuesta))
    cuerpo = obtener(planeacion, "ia").json()
    actividades = seccion(cuerpo, "actividades")
    assert actividades["parrafos"] == [] and actividades["items"] == []
    assert actividades["tabla"][0] == ["Momento", "Actividades"]


def test_respuesta_de_ia_mal_formada_usa_el_modo_manual(planeacion, monkeypatch):
    monkeypatch.setattr("app.redaccion.obtener_proveedor", lambda *_, **__: ProveedorFalso("esto no es json"))
    cuerpo = obtener(planeacion, "ia").json()
    assert cuerpo["modo"] == "manual"
    assert "No se usó la IA" in cuerpo["aviso"]


def test_sin_ia_configurada_usa_el_modo_manual(planeacion, monkeypatch):
    from app.ai.provider import SinProveedor
    monkeypatch.setattr("app.redaccion.obtener_proveedor", lambda *_, **__: SinProveedor())
    cuerpo = obtener(planeacion, "ia").json()
    assert cuerpo["modo"] == "manual"


def test_modo_no_valido_se_rechaza(planeacion):
    assert obtener(planeacion, "otro").status_code == 422


def test_otro_docente_no_ve_el_documento(planeacion):
    client = planeacion["client"]
    otro = docente_en(client, planeacion["admin"], planeacion["escuela"], "docente02")
    r = client.get(f"/planeaciones/{planeacion['pid']}/documento", params={"modo": "manual"}, headers=cabecera(otro))
    assert r.status_code == 404


def _editar_body(d):
    cuerpo = obtener(d, "manual").json()
    orden = [s["clave"] for s in cuerpo["secciones"]]
    textos = {}
    for s in cuerpo["secciones"]:
        if s["clave"] in {"datos", "actividades"}:
            continue
        textos[s["clave"]] = {"titulo": s["titulo"], "parrafos": s["parrafos"], "items": s["items"], "pendientes": s["pendientes"]}
    return orden, textos


def _put(d, orden, textos):
    return d["client"].put(f"/planeaciones/{d['pid']}/documento-editado", headers=cabecera(d["docente"]),
                           json={"orden": orden, "textos": textos})


def test_editar_texto_y_reordenar_se_guarda(planeacion):
    orden, textos = _editar_body(planeacion)
    textos["objetivos"]["parrafos"] = ["Texto propio del docente."]
    nuevo_orden = list(reversed(orden))
    r = _put(planeacion, nuevo_orden, textos)
    assert r.status_code == 200, r.text
    assert r.json()["editado"] is True
    assert [s["clave"] for s in r.json()["secciones"]] == nuevo_orden
    lectura = planeacion["client"].get(f"/planeaciones/{planeacion['pid']}/documento-editado", headers=cabecera(planeacion["docente"]))
    assert seccion(lectura.json(), "objetivos")["parrafos"] == ["Texto propio del docente."]


def test_actividades_y_datos_siguen_saliendo_de_la_planeacion(planeacion):
    orden, textos = _editar_body(planeacion)
    _put(planeacion, orden, textos)
    cuerpo = planeacion["client"].get(f"/planeaciones/{planeacion['pid']}/documento-editado", headers=cabecera(planeacion["docente"])).json()
    assert seccion(cuerpo, "datos")["tabla"]
    assert seccion(cuerpo, "actividades")["tabla"]


def test_orden_invalido_o_seccion_no_editable_se_rechaza(planeacion):
    orden, textos = _editar_body(planeacion)
    assert _put(planeacion, orden[:-1], textos).status_code == 422
    textos_malos = {**textos, "actividades": {"titulo": "x", "parrafos": [], "items": [], "pendientes": []}}
    assert _put(planeacion, orden, textos_malos).status_code == 422


def test_texto_vacio_en_titulo_se_rechaza(planeacion):
    orden, textos = _editar_body(planeacion)
    textos["objetivos"]["titulo"] = "   "
    assert _put(planeacion, orden, textos).status_code == 422


def test_regenerar_descarta_la_edicion(planeacion):
    orden, textos = _editar_body(planeacion)
    textos["objetivos"]["parrafos"] = ["Cambio."]
    _put(planeacion, orden, textos)
    r = planeacion["client"].delete(f"/planeaciones/{planeacion['pid']}/documento-editado", headers=cabecera(planeacion["docente"]))
    assert r.status_code == 204
    cuerpo = planeacion["client"].get(f"/planeaciones/{planeacion['pid']}/documento-editado", headers=cabecera(planeacion["docente"])).json()
    assert cuerpo["editado"] is False
    assert "Cambio." not in str(cuerpo)


def test_exportar_usa_el_texto_editado(planeacion):
    orden, textos = _editar_body(planeacion)
    textos["objetivos"]["parrafos"] = ["Frase única para exportar."]
    _put(planeacion, orden, textos)
    r = planeacion["client"].get(f"/planeaciones/{planeacion['pid']}/exportar",
                                 params={"formato": "pdf", "plantilla": "institucional"},
                                 headers=cabecera(planeacion["docente"]))
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")


def test_otro_docente_no_puede_editar(planeacion, client):
    orden, textos = _editar_body(planeacion)
    otro = docente_en(client, planeacion["admin"], planeacion["escuela"], "docente02")
    r = client.put(f"/planeaciones/{planeacion['pid']}/documento-editado", headers=cabecera(otro),
                   json={"orden": orden, "textos": textos})
    assert r.status_code == 404
