import io

import docx
import openpyxl
import pytest

from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401
from tests.test_planeaciones import _datos

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def docx_de_prueba() -> bytes:
    d = docx.Document()
    d.add_paragraph("Asignatura:")
    d.add_paragraph("Propósito: ____")
    tabla = d.add_table(rows=2, cols=2)
    tabla.cell(0, 0).text = "Grupo:"
    tabla.cell(1, 0).text = "Fecha de inicio:"
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def xlsx_de_prueba() -> bytes:
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja["A1"] = "Asignatura:"
    hoja["A2"] = "Tema:"
    hoja["A3"] = "Fecha de inicio:"
    buf = io.BytesIO()
    libro.save(buf)
    return buf.getvalue()


class ProveedorFalso:
    nombre = "falso"

    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.llamadas = []

    def responder(self, mensaje, sistema=None, max_tokens=None):
        self.llamadas.append(mensaje)
        return self.respuesta


@pytest.fixture
def listo(client, monkeypatch):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    otro = docente_en(client, admin, escuela, "docente02")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    pid = client.post("/planeaciones", headers=cabecera(docente), json=_datos(grupo)).json()["id"]
    subida = client.post(
        "/formatos", headers=cabecera(docente), data={"nombre": "Formato escolar"},
        files={"archivo": ("formato.docx", docx_de_prueba(), MIME_DOCX)},
    )
    assert subida.status_code == 201, subida.text
    return {
        "client": client, "docente": docente, "otro": otro, "pid": pid,
        "fid": subida.json()["id"], "monkeypatch": monkeypatch, "campos": subida.json()["campos"],
    }


def _campo(campos, etiqueta):
    return next(c for c in campos if c["etiqueta"] == etiqueta)


def test_detecta_campos_y_sugiere_mapeo_en_docx(listo):
    campos = listo["campos"]
    etiquetas = [c["etiqueta"] for c in campos]
    assert etiquetas == ["Asignatura", "Propósito", "Grupo", "Fecha de inicio"]
    assert _campo(campos, "Asignatura")["campo_planeacion"] == "asignatura"
    assert _campo(campos, "Propósito")["campo_planeacion"] == "proposito"
    assert _campo(campos, "Grupo")["campo_planeacion"] == "grupo"


def test_detecta_campos_y_sugiere_mapeo_en_xlsx(listo):
    r = listo["client"].post(
        "/formatos", headers=cabecera(listo["docente"]), data={"nombre": "Excel"},
        files={"archivo": ("formato.xlsx", xlsx_de_prueba(), MIME_XLSX)},
    )
    assert r.status_code == 201, r.text
    campos = r.json()["campos"]
    assert [c["campo_planeacion"] for c in campos] == ["asignatura", "temas", "fecha_inicio"]


def test_vista_previa_toma_los_datos_de_la_planeacion(listo):
    r = listo["client"].get(
        f"/formatos/{listo['fid']}/vista-previa", params={"planeacion_id": listo["pid"]},
        headers=cabecera(listo["docente"]),
    )
    valores = {c["etiqueta"]: c["valor"] for c in r.json()["campos"]}
    assert valores["Asignatura"] == "Matemáticas"
    assert valores["Grupo"] == "2A"
    assert valores["Fecha de inicio"] == "2026-09-07"


def test_genera_docx_con_los_datos(listo):
    r = listo["client"].post(
        f"/formatos/{listo['fid']}/generar", headers=cabecera(listo["docente"]),
        json={"planeacion_id": listo["pid"], "valores": {}},
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == MIME_DOCX
    assert "attachment" in r.headers["content-disposition"]
    documento = docx.Document(io.BytesIO(r.content))
    textos = [p.text for p in documento.paragraphs]
    assert "Asignatura: Matemáticas" in textos
    assert "Propósito: Reconocer fracciones equivalentes" in textos
    assert documento.tables[0].cell(0, 1).text == "2A"


def test_correccion_manual_tiene_prioridad(listo):
    campo = _campo(listo["campos"], "Asignatura")["id"]
    r = listo["client"].post(
        f"/formatos/{listo['fid']}/generar", headers=cabecera(listo["docente"]),
        json={"planeacion_id": listo["pid"], "valores": {campo: "Ciencias naturales"}},
    )
    documento = docx.Document(io.BytesIO(r.content))
    assert "Asignatura: Ciencias naturales" in [p.text for p in documento.paragraphs]


def test_genera_xlsx_con_los_datos(listo):
    subida = listo["client"].post(
        "/formatos", headers=cabecera(listo["docente"]), data={"nombre": "Excel"},
        files={"archivo": ("formato.xlsx", xlsx_de_prueba(), MIME_XLSX)},
    ).json()
    r = listo["client"].post(
        f"/formatos/{subida['id']}/generar", headers=cabecera(listo["docente"]),
        json={"planeacion_id": listo["pid"], "valores": {}},
    )
    libro = openpyxl.load_workbook(io.BytesIO(r.content))
    hoja = libro.active
    assert hoja["B1"].value == "Matemáticas"
    assert hoja["B2"].value == "Fracciones"
    assert hoja["B3"].value == "2026-09-07"


def test_el_original_no_se_modifica(listo):
    from app.config import get_settings

    archivo = get_settings().data_dir / "formatos"
    antes = {p.name: p.read_bytes() for p in archivo.iterdir()}
    listo["client"].post(
        f"/formatos/{listo['fid']}/generar", headers=cabecera(listo["docente"]),
        json={"planeacion_id": listo["pid"], "valores": {}},
    )
    despues = {p.name: p.read_bytes() for p in archivo.iterdir()}
    assert antes == despues


def test_mapeo_se_puede_corregir(listo):
    campo = _campo(listo["campos"], "Grupo")["id"]
    r = listo["client"].put(
        f"/formatos/{listo['fid']}", headers=cabecera(listo["docente"]),
        json={"nombre": "Formato escolar 2", "campos": [{"id": campo, "campo_planeacion": "institucion"}]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["nombre"] == "Formato escolar 2"
    assert _campo(r.json()["campos"], "Grupo")["campo_planeacion"] == "institucion"


def test_mapeo_con_campo_inexistente_se_rechaza(listo):
    campo = listo["campos"][0]["id"]
    r = listo["client"].put(
        f"/formatos/{listo['fid']}", headers=cabecera(listo["docente"]),
        json={"nombre": "X", "campos": [{"id": campo, "campo_planeacion": "inventado"}]},
    )
    assert r.status_code == 422


def test_otro_docente_no_ve_ni_usa_el_formato(listo):
    h = cabecera(listo["otro"])
    assert listo["client"].get(f"/formatos/{listo['fid']}", headers=h).status_code == 404
    assert listo["client"].get(f"/formatos/{listo['fid']}/vista-previa", params={"planeacion_id": listo["pid"]}, headers=h).status_code == 404
    assert listo["client"].get("/formatos", headers=h).json() == []


def test_otro_docente_no_usa_mi_planeacion_en_el_formato(listo):
    r = listo["client"].get(
        f"/formatos/{listo['fid']}/vista-previa", params={"planeacion_id": listo["pid"]},
        headers=cabecera(listo["otro"]),
    )
    assert r.status_code == 404


def test_rechaza_extension_no_soportada(listo):
    r = listo["client"].post(
        "/formatos", headers=cabecera(listo["docente"]), data={"nombre": "TXT"},
        files={"archivo": ("formato.txt", b"texto", "text/plain")},
    )
    assert r.status_code == 422
    assert "Solo se aceptan" in r.json()["detail"]


def test_rechaza_archivo_danado(listo):
    r = listo["client"].post(
        "/formatos", headers=cabecera(listo["docente"]), data={"nombre": "Roto"},
        files={"archivo": ("roto.docx", b"esto no es un zip", MIME_DOCX)},
    )
    assert r.status_code == 422


def test_rechaza_archivo_sin_campos(listo):
    buf = io.BytesIO()
    documento = docx.Document()
    documento.add_paragraph("Texto libre sin campos")
    documento.save(buf)
    r = listo["client"].post(
        "/formatos", headers=cabecera(listo["docente"]), data={"nombre": "Vacío"},
        files={"archivo": ("vacio.docx", buf.getvalue(), MIME_DOCX)},
    )
    assert r.status_code == 422
    assert "No encontramos campos" in r.json()["detail"]


def test_rechaza_archivo_demasiado_grande(listo):
    r = listo["client"].post(
        "/formatos", headers=cabecera(listo["docente"]), data={"nombre": "Grande"},
        files={"archivo": ("grande.docx", b"0" * (5 * 1024 * 1024 + 10), MIME_DOCX)},
    )
    assert r.status_code == 422


def test_eliminar_quita_formato_y_archivo(listo):
    from app.config import get_settings

    h = cabecera(listo["docente"])
    assert listo["client"].delete(f"/formatos/{listo['fid']}", headers=h).status_code == 204
    assert listo["client"].get(f"/formatos/{listo['fid']}", headers=h).status_code == 404
    assert list((get_settings().data_dir / "formatos").iterdir()) == []


def test_sugerir_sin_ia_no_inventa(listo):
    campo = listo["campos"][0]["id"]
    r = listo["client"].post(
        f"/formatos/{listo['fid']}/sugerir", headers=cabecera(listo["docente"]),
        json={"planeacion_id": listo["pid"], "campo_id": campo},
    )
    assert r.json()["estado"] == "ia_no_configurada"
    assert r.json()["sugerencias"] == []


def test_sugerir_con_proveedor_usa_la_etiqueta_del_campo(listo):
    falso = ProveedorFalso('["Resolver problemas con fracciones equivalentes."]')
    listo["monkeypatch"].setattr("app.routers.formatos.obtener_proveedor", lambda *_, **__: falso)
    campo = _campo(listo["campos"], "Propósito")["id"]
    r = listo["client"].post(
        f"/formatos/{listo['fid']}/sugerir", headers=cabecera(listo["docente"]),
        json={"planeacion_id": listo["pid"], "campo_id": campo},
    )
    assert r.json()["estado"] == "ok"
    assert r.json()["sugerencias"] == ["Resolver problemas con fracciones equivalentes."]
    assert "Sección del formato: Propósito" in falso.llamadas[0]


def test_renombra_campo_y_lo_quita_del_llenado(listo):
    asignatura = _campo(listo["campos"], "Asignatura")["id"]
    grupo = _campo(listo["campos"], "Grupo")["id"]
    r = listo["client"].put(
        f"/formatos/{listo['fid']}", headers=cabecera(listo["docente"]),
        json={
            "nombre": "Formato escolar",
            "campos": [
                {"id": asignatura, "campo_planeacion": "asignatura", "etiqueta": "Materia"},
                {"id": grupo, "eliminar": True},
            ],
        },
    )
    assert r.status_code == 200, r.text
    etiquetas = [c["etiqueta"] for c in r.json()["campos"]]
    assert "Materia" in etiquetas
    assert "Grupo" not in etiquetas
    gen = listo["client"].post(
        f"/formatos/{listo['fid']}/generar", headers=cabecera(listo["docente"]),
        json={"planeacion_id": listo["pid"], "valores": {}},
    )
    textos = [p.text for p in docx.Document(io.BytesIO(gen.content)).paragraphs]
    assert "Materia: Matemáticas" in textos  # el campo renombrado usa su nueva etiqueta
    assert not any(t.startswith("Grupo:") for t in textos)  # el campo quitado no se llena
