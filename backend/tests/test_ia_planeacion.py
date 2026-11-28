import pytest

from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401
from tests.test_planeaciones import _datos


class ProveedorFalso:
    nombre = "falso"

    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.llamadas = []

    def responder(self, mensaje, sistema=None, max_tokens=None):
        self.llamadas.append({"mensaje": mensaje, "sistema": sistema, "max_tokens": max_tokens})
        return self.respuesta


@pytest.fixture
def preparado(client, monkeypatch):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    otro = docente_en(client, admin, escuela, "docente02")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo, proposito="Propósito inicial")).json()["id"]
    return {"client": client, "docente": docente, "otro": otro, "grupo": grupo, "pid": pid, "monkeypatch": monkeypatch}


def _proveedor(preparado, respuesta):
    falso = ProveedorFalso(respuesta)
    preparado["monkeypatch"].setattr("app.routers.ia.obtener_proveedor", lambda *_, **__: falso)
    return falso


def test_acciones_por_campo_son_publicas(preparado):
    r = preparado["client"].get("/ia/planeacion/acciones", headers=cabecera(preparado["docente"]))
    assert r.status_code == 200
    ids = [a["id"] for a in r.json()["proposito"]]
    assert "completar_proposito" in ids and "mejorar_redaccion" in ids


def test_sin_proveedor_no_inventa_sugerencias(preparado):
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={"accion": "completar_proposito", "campo": "proposito", "planeacion_id": preparado["pid"]},
    )
    assert r.status_code == 200
    assert r.json()["estado"] == "ia_no_configurada"
    assert r.json()["sugerencias"] == []


def test_accion_que_no_aplica_al_campo_se_rechaza(preparado):
    _proveedor(preparado, "[]")
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={"accion": "sugerir_recursos", "campo": "proposito", "planeacion_id": preparado["pid"]},
    )
    assert r.status_code == 422


def test_mejorar_exige_texto(preparado):
    _proveedor(preparado, "[]")
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={"accion": "mejorar_redaccion", "campo": "proposito", "planeacion_id": preparado["pid"], "texto_actual": "  "},
    )
    assert r.status_code == 422


def test_planeacion_ajena_no_se_sugiere(preparado):
    _proveedor(preparado, '["x"]')
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["otro"]),
        json={"accion": "completar_proposito", "campo": "proposito", "planeacion_id": preparado["pid"]},
    )
    assert r.status_code == 404


def test_contexto_del_grupo_y_sin_calificaciones(preparado):
    falso = _proveedor(preparado, '["Reconocer fracciones equivalentes en situaciones cotidianas."]')
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={"accion": "completar_proposito", "campo": "proposito", "planeacion_id": preparado["pid"]},
    )
    assert r.json()["estado"] == "ok"
    llamada = falso.llamadas[0]
    assert "Nivel educativo: secundaria" in llamada["mensaje"]
    assert "Institución: Escuela Alfa" in llamada["mensaje"]
    assert "Grupo: 2A" in llamada["mensaje"]
    assert "No asignes calificaciones" in llamada["sistema"]


def test_interpreta_respuesta_sin_json(preparado):
    _proveedor(preparado, "- Actividad A\n- Actividad B")
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={"accion": "sugerir_actividades_inicio", "campo": "actividades_inicio", "planeacion_id": preparado["pid"]},
    )
    assert r.json()["sugerencias"] == ["Actividad A", "Actividad B"]


def test_reemplazar_devuelve_una_sola_sugerencia(preparado):
    _proveedor(preparado, '["Uno", "Dos", "Tres"]')
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={"accion": "resumir", "campo": "proposito", "planeacion_id": preparado["pid"], "texto_actual": "Texto largo"},
    )
    assert r.json()["sugerencias"] == ["Uno"]


def test_no_modifica_la_planeacion(preparado):
    _proveedor(preparado, '["Propósito nuevo"]')
    preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={"accion": "completar_proposito", "campo": "proposito", "planeacion_id": preparado["pid"]},
    )
    detalle = preparado["client"].get(f"/planeaciones/{preparado['pid']}", headers=cabecera(preparado["docente"])).json()
    assert detalle["proposito"] == "Propósito inicial"


def test_nuevo_grupo_sin_planeacion_usa_datos_del_formulario(preparado):
    falso = _proveedor(preparado, '["Ejemplo"]')
    r = preparado["client"].post(
        "/ia/planeacion/sugerir",
        headers=cabecera(preparado["docente"]),
        json={
            "accion": "completar_proposito", "campo": "proposito", "group_id": preparado["grupo"],
            "asignatura": "Ciencias", "titulo": "Mezclas", "temas": ["Solubilidad"],
        },
    )
    assert r.json()["estado"] == "ok"
    assert "Asignatura: Ciencias" in falso.llamadas[0]["mensaje"]
    assert "Solubilidad" in falso.llamadas[0]["mensaje"]


from app.ai.alcance import MENSAJE_FUERA_DE_ALCANCE, SISTEMA_ALCANCE  # noqa: E402


def _chat(preparado, respuesta, mensaje="¿Cómo creo un grupo?"):
    falso = _proveedor(preparado, respuesta)
    r = preparado["client"].post("/ia/chat", headers=cabecera(preparado["docente"]), json={"mensaje": mensaje})
    return r.json(), falso


def test_chat_responde_preguntas_de_la_app(preparado):
    datos, falso = _chat(preparado, '{"en_alcance": true, "respuesta": "Vaya a Grupos y pulse Nuevo grupo."}')
    assert datos["estado"] == "ok"
    assert datos["respuesta"] == "Vaya a Grupos y pulse Nuevo grupo."
    assert falso.llamadas[0]["sistema"] == SISTEMA_ALCANCE


def test_chat_rechaza_temas_ajenos_sin_mostrar_la_respuesta_del_modelo(preparado):
    datos, _ = _chat(preparado, '{"en_alcance": false, "respuesta": "Aquí tiene una receta de pastel"}', mensaje="Receta de pastel")
    assert datos["estado"] == "fuera_de_alcance"
    assert datos["respuesta"] == MENSAJE_FUERA_DE_ALCANCE
    assert "pastel" not in datos["respuesta"]


def test_chat_trata_respuesta_mal_formada_como_fuera_de_alcance(preparado):
    datos, _ = _chat(preparado, "Claro, aquí va la respuesta sin formato")
    assert datos["estado"] == "fuera_de_alcance"


def test_chat_en_alcance_sin_texto_es_fuera_de_alcance(preparado):
    datos, _ = _chat(preparado, '{"en_alcance": true, "respuesta": "  "}')
    assert datos["estado"] == "fuera_de_alcance"


def test_historial_no_guarda_la_respuesta_fuera_de_alcance(preparado):
    _chat(preparado, '{"en_alcance": false, "respuesta": "Texto ajeno"}', mensaje="Recomiéndame una película")
    historial = preparado["client"].get("/ia/historial", headers=cabecera(preparado["docente"])).json()
    contenidos = [m["contenido"] for m in historial]
    assert MENSAJE_FUERA_DE_ALCANCE in contenidos
    assert "Texto ajeno" not in contenidos
