import io
import json

import docx
import pytest
from reportlab.pdfgen import canvas

from app.ai.provider import SinProveedor
from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401


class ProveedorFalso:
    nombre = "falso"

    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.mensajes = []

    def responder(self, mensaje, sistema=None, max_tokens=None):
        self.mensajes.append((mensaje, sistema))
        return self.respuesta


@pytest.fixture
def ctx(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    otro = docente_en(client, admin, escuela, "docente02")
    return {"client": client, "docente": docente, "otro": otro, "grupo": grupo, "escuela": escuela}


def subir(c, nombre, contenido, asignatura="Matemáticas", group_id=None, token=None):
    return c["client"].post(
        "/materiales",
        headers=cabecera(token or c["docente"]),
        data={"group_id": str(group_id or c["grupo"]), "asignatura": asignatura, "nombre": ""},
        files={"archivo": (nombre, contenido, "application/octet-stream")},
    )


def docx_con(texto):
    documento = docx.Document()
    documento.add_paragraph(texto)
    buffer = io.BytesIO()
    documento.save(buffer)
    return buffer.getvalue()


def pdf_con(texto):
    buffer = io.BytesIO()
    lienzo = canvas.Canvas(buffer)
    lienzo.drawString(72, 720, texto)
    lienzo.save()
    return buffer.getvalue()


def test_sube_txt_y_lo_lee(ctx):
    r = subir(ctx, "fracciones.txt", "Las fracciones equivalentes tienen el mismo valor.".encode())
    assert r.status_code == 201, r.text
    assert r.json()["tipo"] == "txt" and r.json()["caracteres"] > 0
    detalle = ctx["client"].get(f"/materiales/{r.json()['id']}", headers=cabecera(ctx["docente"])).json()
    assert "mismo valor" in detalle["texto"]


def test_sube_word_y_lee_parrafos(ctx):
    r = subir(ctx, "clase.docx", docx_con("Multiplicación de decimales en la vida diaria."))
    assert r.status_code == 201, r.text
    detalle = ctx["client"].get(f"/materiales/{r.json()['id']}", headers=cabecera(ctx["docente"])).json()
    assert "decimales" in detalle["texto"]


def test_sube_pdf_con_texto(ctx):
    r = subir(ctx, "lectura.pdf", pdf_con("Proporcionalidad directa"))
    assert r.status_code == 201, r.text
    detalle = ctx["client"].get(f"/materiales/{r.json()['id']}", headers=cabecera(ctx["docente"])).json()
    assert "Proporcionalidad" in detalle["texto"]


def test_rechaza_extension_no_soportada(ctx):
    assert subir(ctx, "foto.png", b"\x89PNG").status_code == 422
    assert subir(ctx, "programa.exe", b"MZ").status_code == 422


def test_rechaza_archivo_vacio_o_sin_texto(ctx):
    assert subir(ctx, "vacio.txt", b"").status_code == 422
    assert subir(ctx, "blanco.txt", b"   \n  ").status_code == 422


def test_rechaza_word_y_pdf_daniados(ctx):
    assert subir(ctx, "roto.docx", b"no es zip").status_code == 422
    assert subir(ctx, "roto.pdf", b"no es pdf").status_code == 422


def test_no_sube_a_grupo_de_otro_docente(ctx):
    r = subir(ctx, "a.txt", b"hola", token=ctx["otro"])
    assert r.status_code == 404


def test_listar_filtra_por_grupo(ctx):
    subir(ctx, "uno.txt", b"uno")
    r = ctx["client"].get(f"/materiales?group_id={ctx['grupo']}", headers=cabecera(ctx["docente"]))
    assert r.status_code == 200 and len(r.json()) == 1
    assert ctx["client"].get("/materiales?group_id=999", headers=cabecera(ctx["docente"])).json() == []


def test_otro_docente_no_ve_ni_elimina(ctx):
    mid = subir(ctx, "uno.txt", b"uno").json()["id"]
    assert ctx["client"].get(f"/materiales/{mid}", headers=cabecera(ctx["otro"])).status_code == 404
    assert ctx["client"].delete(f"/materiales/{mid}", headers=cabecera(ctx["otro"])).status_code == 404


def test_eliminar_borra_el_material_y_su_archivo(ctx, tmp_path):
    mid = subir(ctx, "uno.txt", b"uno").json()["id"]
    r = ctx["client"].delete(f"/materiales/{mid}", headers=cabecera(ctx["docente"]))
    assert r.status_code == 204
    assert ctx["client"].get(f"/materiales/{mid}", headers=cabecera(ctx["docente"])).status_code == 404


def test_propuesta_sin_ia_responde_503(ctx, monkeypatch):
    monkeypatch.setattr("app.materiales.obtener_proveedor", lambda *_, **__: SinProveedor())
    mid = subir(ctx, "uno.txt", b"uno").json()["id"]
    r = ctx["client"].post(f"/materiales/{mid}/propuesta", headers=cabecera(ctx["docente"]))
    assert r.status_code == 503


def test_propuesta_con_ia_no_guarda_nada(ctx, monkeypatch):
    falso = ProveedorFalso(json.dumps({"temas": ["Fracciones equivalentes"], "contenidos": ["Amplificación"]}))
    monkeypatch.setattr("app.materiales.obtener_proveedor", lambda *_, **__: falso)
    mid = subir(ctx, "uno.txt", "Texto del material".encode()).json()["id"]
    r = ctx["client"].post(f"/materiales/{mid}/propuesta", headers=cabecera(ctx["docente"]))
    assert r.status_code == 200, r.text
    assert r.json()["temas"] == ["Fracciones equivalentes"]
    assert r.json()["contenidos"] == ["Amplificación"]
    assert "La app no las guardó" in r.json()["aviso"]
    mensaje, sistema = falso.mensajes[0]
    assert "Texto del material" in mensaje
    assert "No inventes" in sistema
    detalle = ctx["client"].get(f"/materiales/{mid}", headers=cabecera(ctx["docente"])).json()
    assert detalle["texto"] == "Texto del material"


def test_propuesta_con_respuesta_invalida_responde_503(ctx, monkeypatch):
    monkeypatch.setattr("app.materiales.obtener_proveedor", lambda *_, **__: ProveedorFalso("no es json"))
    mid = subir(ctx, "uno.txt", b"uno").json()["id"]
    r = ctx["client"].post(f"/materiales/{mid}/propuesta", headers=cabecera(ctx["docente"]))
    assert r.status_code == 503


def test_propuesta_descarta_elementos_no_texto_y_limita_la_lista(ctx, monkeypatch):
    datos = {"temas": ["ok", 5, "  ", *[f"t{i}" for i in range(20)]], "contenidos": ["c"]}
    monkeypatch.setattr("app.materiales.obtener_proveedor", lambda *_, **__: ProveedorFalso(json.dumps(datos)))
    mid = subir(ctx, "uno.txt", b"uno").json()["id"]
    r = ctx["client"].post(f"/materiales/{mid}/propuesta", headers=cabecera(ctx["docente"]))
    assert r.status_code == 200, r.text
    assert r.json()["temas"][:2] == ["ok", "t0"] and len(r.json()["temas"]) == 8
    assert r.json()["contenidos"] == ["c"]


def test_propuesta_con_contenidos_que_no_son_lista_responde_503(ctx, monkeypatch):
    datos = {"temas": ["ok"], "contenidos": "no es lista"}
    monkeypatch.setattr("app.materiales.obtener_proveedor", lambda *_, **__: ProveedorFalso(json.dumps(datos)))
    mid = subir(ctx, "uno.txt", b"uno").json()["id"]
    assert ctx["client"].post(f"/materiales/{mid}/propuesta", headers=cabecera(ctx["docente"])).status_code == 503


def test_busca_texto_en_materiales_propios(ctx):
    subir(ctx, "fracciones.txt", "Las fracciones equivalentes tienen el mismo valor en la recta numérica.".encode())
    subir(ctx, "historia.txt", "La independencia de México inició en 1810.".encode(), asignatura="Historia")
    r = ctx["client"].get("/materiales/buscar", params={"q": "FRACCIONES"}, headers=cabecera(ctx["docente"]))
    assert r.status_code == 200, r.text
    resultados = r.json()
    assert [m["nombre"] for m in resultados] == ["fracciones.txt"]
    assert any("fracciones" in f.lower() for f in resultados[0]["fragmentos"])


def test_busqueda_no_muestra_materiales_de_otro_docente(ctx):
    subir(ctx, "secreto.txt", "Contenido privado del docente uno.".encode())
    r = ctx["client"].get("/materiales/buscar", params={"q": "privado"}, headers=cabecera(ctx["otro"]))
    assert r.status_code == 200
    assert r.json() == []


def test_busqueda_exige_al_menos_dos_caracteres(ctx):
    r = ctx["client"].get("/materiales/buscar", params={"q": "a"}, headers=cabecera(ctx["docente"]))
    assert r.status_code == 422