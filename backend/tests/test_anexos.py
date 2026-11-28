import io

import docx
import pytest

from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401
from tests.test_planeaciones import _datos


@pytest.fixture
def ctx(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    otro = docente_en(client, admin, escuela, "docente02")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    return {"client": client, "docente": docente, "otro": otro, "grupo": grupo, "pid": pid, "escuela": escuela}


def material(c, nombre="lectura.txt", texto=b"Las fracciones equivalentes tienen el mismo valor.", token=None):
    r = c["client"].post(
        "/materiales",
        headers=cabecera(token or c["docente"]),
        data={"group_id": str(c["grupo"]), "asignatura": "Matemáticas", "nombre": ""},
        files={"archivo": (nombre, texto, "application/octet-stream")},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def fijar_anexos(c, ids, token=None):
    return c["client"].put(f"/planeaciones/{c['pid']}/anexos", headers=cabecera(token or c["docente"]), json={"material_ids": ids})


def seccion_anexos(cuerpo):
    return next((s for s in cuerpo["secciones"] if s["clave"] == "anexos"), None)


def test_sin_anexos_el_documento_no_tiene_seccion(ctx):
    cuerpo = ctx["client"].get(f"/planeaciones/{ctx['pid']}/documento", params={"modo": "manual"}, headers=cabecera(ctx["docente"])).json()
    assert seccion_anexos(cuerpo) is None


def test_adjuntar_material_lo_muestra_al_final_del_documento(ctx):
    mid = material(ctx)
    r = fijar_anexos(ctx, [mid])
    assert r.status_code == 200, r.text
    assert r.json()[0]["nombre"] == "lectura.txt"
    cuerpo = ctx["client"].get(f"/planeaciones/{ctx['pid']}/documento", params={"modo": "manual"}, headers=cabecera(ctx["docente"])).json()
    anexos = seccion_anexos(cuerpo)
    assert anexos is not None and cuerpo["secciones"][-1]["clave"] == "anexos"
    assert any("lectura.txt" in parrafo for parrafo in anexos["parrafos"])
    assert any("mismo valor" in parrafo for parrafo in anexos["parrafos"])


def test_el_documento_editado_tambien_incluye_anexos(ctx):
    fijar_anexos(ctx, [material(ctx)])
    cuerpo = ctx["client"].get(f"/planeaciones/{ctx['pid']}/documento-editado", headers=cabecera(ctx["docente"])).json()
    assert seccion_anexos(cuerpo) is not None


def test_reemplazar_y_quitar_anexos(ctx):
    a = material(ctx, "uno.txt", b"uno")
    b = material(ctx, "dos.txt", b"dos")
    fijar_anexos(ctx, [a, b])
    assert [x["nombre"] for x in ctx["client"].get(f"/planeaciones/{ctx['pid']}/anexos", headers=cabecera(ctx["docente"])).json()] == ["uno.txt", "dos.txt"]
    fijar_anexos(ctx, [b])
    assert [x["nombre"] for x in ctx["client"].get(f"/planeaciones/{ctx['pid']}/anexos", headers=cabecera(ctx["docente"])).json()] == ["dos.txt"]
    fijar_anexos(ctx, [])
    assert ctx["client"].get(f"/planeaciones/{ctx['pid']}/anexos", headers=cabecera(ctx["docente"])).json() == []


def test_no_acepta_material_de_otro_docente_ni_repetidos_ni_exceso(ctx):
    otro_grupo = grupo_en(ctx["client"], ctx["otro"], ctx["escuela"], "3B").json()["id"]
    ajeno = ctx["client"].post(
        "/materiales",
        headers=cabecera(ctx["otro"]),
        data={"group_id": str(otro_grupo), "asignatura": "Historia", "nombre": ""},
        files={"archivo": ("ajeno.txt", b"ajeno", "application/octet-stream")},
    ).json()["id"]
    assert fijar_anexos(ctx, [ajeno]).status_code == 422
    propio = material(ctx)
    assert fijar_anexos(ctx, [propio, propio]).status_code == 422
    assert fijar_anexos(ctx, [propio] * 11).status_code == 422


def test_otro_docente_no_ve_los_anexos(ctx):
    fijar_anexos(ctx, [material(ctx)])
    assert ctx["client"].get(f"/planeaciones/{ctx['pid']}/anexos", headers=cabecera(ctx["otro"])).status_code == 404


def test_exportar_docx_incluye_el_texto_del_anexo(ctx):
    fijar_anexos(ctx, [material(ctx, "lectura.txt", b"Frase unica del anexo para exportar.")])
    r = ctx["client"].get(f"/planeaciones/{ctx['pid']}/exportar", params={"formato": "docx", "plantilla": "institucional"}, headers=cabecera(ctx["docente"]))
    assert r.status_code == 200
    documento = docx.Document(io.BytesIO(r.content))
    textos = "\n".join(p.text for p in documento.paragraphs)
    assert "Frase unica del anexo para exportar." in textos


def test_exportar_pdf_con_anexos_funciona(ctx):
    fijar_anexos(ctx, [material(ctx)])
    r = ctx["client"].get(f"/planeaciones/{ctx['pid']}/exportar", params={"formato": "pdf", "plantilla": "academico"}, headers=cabecera(ctx["docente"]))
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


def test_eliminar_material_quita_su_anexo(ctx):
    mid = material(ctx)
    fijar_anexos(ctx, [mid])
    assert ctx["client"].delete(f"/materiales/{mid}", headers=cabecera(ctx["docente"])).status_code == 204
    assert ctx["client"].get(f"/planeaciones/{ctx['pid']}/anexos", headers=cabecera(ctx["docente"])).json() == []


def test_eliminar_planeacion_con_anexos(ctx):
    fijar_anexos(ctx, [material(ctx)])
    assert ctx["client"].delete(f"/planeaciones/{ctx['pid']}", headers=cabecera(ctx["docente"])).status_code == 204
