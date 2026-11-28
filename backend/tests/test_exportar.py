import io

import docx
import pytest

from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en, grupo_en  # noqa: F401
from tests.test_planeaciones import _datos


@pytest.fixture
def planeacion(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    otro = docente_en(client, admin, escuela, "docente02")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    pid = client.post(
        "/planeaciones", headers=cabecera(docente),
        json=_datos(grupo, proposito="Reconocer fracciones & razones <básicas>", observaciones="Ajustar tiempos"),
    ).json()["id"]
    return {"client": client, "docente": docente, "otro": otro, "pid": pid}


def test_exporta_docx_con_las_secciones(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar", params={"formato": "docx"},
        headers=cabecera(planeacion["docente"]),
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert r.headers["content-disposition"].endswith('.docx"')
    documento = docx.Document(io.BytesIO(r.content))
    textos = [p.text for p in documento.paragraphs]
    assert any(t.endswith("Propósito educativo") for t in textos)
    assert any(t.endswith("Observaciones y adecuaciones") for t in textos)
    assert any("Reconocer fracciones" in t for t in textos)
    assert any("Ajustar tiempos" in t for t in textos)
    tabla_actividades = next(t for t in documento.tables if t.rows[0].cells[0].text == "Momento")
    momentos = [fila.cells[0].text for fila in tabla_actividades.rows]
    assert "Inicio" in momentos and "Cierre" in momentos


def test_exporta_pdf(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar", params={"formato": "pdf"},
        headers=cabecera(planeacion["docente"]),
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert r.headers["content-disposition"].endswith('.pdf"')
    assert len(r.content) > 1000


def test_formato_no_soportado_se_rechaza(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar", params={"formato": "odt"},
        headers=cabecera(planeacion["docente"]),
    )
    assert r.status_code == 422


def test_otro_docente_no_exporta(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar", params={"formato": "pdf"},
        headers=cabecera(planeacion["otro"]),
    )
    assert r.status_code == 404


def test_planeacion_sin_datos_opcionales_se_exporta(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    docente = docente_en(client, admin, escuela, "docente01")
    grupo = grupo_en(client, docente, escuela).json()["id"]
    pid = client.post(
        "/planeaciones", headers=cabecera(docente),
        json={"group_id": grupo, "asignatura": "Español", "titulo": "Cuentos"},
    ).json()["id"]
    for formato in ("docx", "pdf"):
        r = client.get(f"/planeaciones/{pid}/exportar", params={"formato": formato}, headers=cabecera(docente))
        assert r.status_code == 200, r.text


def test_lista_las_plantillas_disponibles(planeacion):
    r = planeacion["client"].get("/planeaciones/plantillas", headers=cabecera(planeacion["docente"]))
    assert r.status_code == 200, r.text
    claves = [p["clave"] for p in r.json()]
    assert {"institucional", "minimalista", "academico", "moderno", "creativo", "clasico"} == set(claves)
    assert all(p["nombre"] and p["descripcion"] and p["color"]["principal"] for p in r.json())


def test_plantilla_cambia_el_estilo_del_docx(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar",
        params={"formato": "docx", "plantilla": "academico"},
        headers=cabecera(planeacion["docente"]),
    )
    assert r.status_code == 200, r.text
    documento = docx.Document(io.BytesIO(r.content))
    assert documento.styles["Normal"].font.name == "Cambria"
    titulo = next(p for p in documento.paragraphs if p.text.endswith("Propósito educativo"))
    assert titulo.text.startswith("2. ")  # la plantilla académica numera las secciones
    assert str(titulo.runs[0].font.color.rgb) == "0F4C5C"


def test_plantilla_se_aplica_al_pdf(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar",
        params={"formato": "pdf", "plantilla": "creativo"},
        headers=cabecera(planeacion["docente"]),
    )
    assert r.status_code == 200, r.text
    assert r.content.startswith(b"%PDF")


def test_sin_plantilla_usa_la_institucional(planeacion):
    sin = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar", params={"formato": "docx"},
        headers=cabecera(planeacion["docente"]),
    )
    con = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar", params={"formato": "docx", "plantilla": "institucional"},
        headers=cabecera(planeacion["docente"]),
    )
    assert docx.Document(io.BytesIO(sin.content)).styles["Normal"].font.name == "Arial"
    assert docx.Document(io.BytesIO(con.content)).styles["Normal"].font.name == "Arial"


def test_plantilla_clasica_usa_tipografia_tradicional(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar", params={"formato": "docx", "plantilla": "clasico"},
        headers=cabecera(planeacion["docente"]),
    )
    assert docx.Document(io.BytesIO(r.content)).styles["Normal"].font.name == "Times New Roman"


def test_exporta_con_modo_ia_sin_proveedor_avisa_y_sigue(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar",
        params={"formato": "docx", "modo": "ia"},
        headers=cabecera(planeacion["docente"]),
    )
    assert r.status_code == 200, r.text
    assert docx.Document(io.BytesIO(r.content)).paragraphs


def test_plantilla_inexistente_se_rechaza(planeacion):
    r = planeacion["client"].get(
        f"/planeaciones/{planeacion['pid']}/exportar",
        params={"formato": "pdf", "plantilla": "no-existe"},
        headers=cabecera(planeacion["docente"]),
    )
    assert r.status_code == 422
