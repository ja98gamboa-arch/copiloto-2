import io

import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.lectura import tesseract_disponible
from tests.test_instituciones import admin_y_dos_escuelas, cabecera, client, docente_en  # noqa: F401

requiere_ocr = pytest.mark.skipif(not tesseract_disponible(), reason="Tesseract con español no está instalado")


def pdf_con_texto() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 700, "Asignatura:")
    c.drawString(72, 680, "Propósito: ______")
    c.save()
    return buf.getvalue()


def png_con_texto() -> bytes:
    imagen = Image.new("RGB", (1400, 500), "white")
    dibujo = ImageDraw.Draw(imagen)
    fuente = ImageFont.load_default(size=56)
    dibujo.text((60, 60), "Asignatura:", fill="black", font=fuente)
    dibujo.text((60, 200), "Grupo: ____________", fill="black", font=fuente)
    buf = io.BytesIO()
    imagen.save(buf, "PNG")
    return buf.getvalue()


def pdf_escaneado() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawImage(ImageReader(io.BytesIO(png_con_texto())), 40, 300, width=520, height=185)
    c.save()
    return buf.getvalue()


class ProveedorFalso:
    nombre = "falso"

    def transcribir_imagen(self, png, instruccion):
        return "Asignatura:\nPropósito: ____"


@pytest.fixture
def docente(client):
    admin, escuela, _ = admin_y_dos_escuelas(client)
    return {"client": client, "token": docente_en(client, admin, escuela, "docente01")}


def subir(d, nombre, contenido):
    return d["client"].post(
        "/formatos", headers=cabecera(d["token"]), data={"nombre": "Escaneado"},
        files={"archivo": (nombre, contenido, "application/octet-stream")},
    )


def test_pdf_con_texto_no_necesita_ocr(docente, monkeypatch):
    monkeypatch.setattr("app.lectura.tesseract_disponible", lambda: False)
    r = subir(docente, "formato.pdf", pdf_con_texto())
    assert r.status_code == 201, r.text
    assert r.json()["origen"] == "texto"
    assert "Asignatura" in [c["etiqueta"] for c in r.json()["campos"]]


@requiere_ocr
def test_imagen_se_lee_con_ocr(docente):
    r = subir(docente, "formato.png", png_con_texto())
    assert r.status_code == 201, r.text
    assert r.json()["origen"] == "ocr"
    assert "Asignatura" in [c["etiqueta"] for c in r.json()["campos"]]


@requiere_ocr
def test_pdf_escaneado_se_lee_con_ocr(docente):
    r = subir(docente, "escaneado.pdf", pdf_escaneado())
    assert r.status_code == 201, r.text
    assert r.json()["origen"] == "ocr"


def test_sin_ocr_usa_la_ia_como_respaldo(docente, monkeypatch):
    monkeypatch.setattr("app.lectura.tesseract_disponible", lambda: False)
    monkeypatch.setattr("app.lectura.obtener_proveedor", lambda *_, **__: ProveedorFalso())
    r = subir(docente, "escaneado.pdf", pdf_escaneado())
    assert r.status_code == 201, r.text
    assert r.json()["origen"] == "ia"
    assert "Asignatura" in [c["etiqueta"] for c in r.json()["campos"]]


def test_sin_ocr_ni_ia_avisa_al_docente(docente, monkeypatch):
    monkeypatch.setattr("app.lectura.tesseract_disponible", lambda: False)
    r = subir(docente, "escaneado.pdf", pdf_escaneado())
    assert r.status_code == 422
    assert "No pudimos leer" in r.json()["detail"]


def test_pdf_danado_se_rechaza(docente):
    r = subir(docente, "roto.pdf", b"%PDF-roto")
    assert r.status_code == 422


def test_imagen_danada_se_rechaza(docente):
    r = subir(docente, "rota.png", b"no es una imagen")
    assert r.status_code == 422


def test_escaneo_demasiado_grande_se_rechaza(docente):
    r = subir(docente, "grande.pdf", b"%PDF" + b"0" * (15 * 1024 * 1024 + 10))
    assert r.status_code == 422


def subir_con_lineas(d, lineas_ocr):
    return d["client"].post(
        "/formatos", headers=cabecera(d["token"]), data={"nombre": "Leído en navegador", "lineas_ocr": lineas_ocr},
        files={"archivo": ("formato.png", png_con_texto(), "application/octet-stream")},
    )


def test_lineas_leidas_en_el_navegador_no_pasan_por_el_ocr_del_servidor(docente, monkeypatch):
    def no_debe_usarse():
        raise AssertionError("El servidor no debe hacer OCR si el navegador envió las líneas")

    monkeypatch.setattr("app.lectura.extraer_lineas", lambda *_: no_debe_usarse())
    r = subir_con_lineas(docente, '["Asignatura:", "Propósito: ____"]')
    assert r.status_code == 201, r.text
    assert r.json()["origen"] == "ocr"
    etiquetas = [c["etiqueta"] for c in r.json()["campos"]]
    assert "Asignatura" in etiquetas and "Propósito" in etiquetas


@pytest.mark.parametrize("lineas_ocr", ["no es json", "{}", "[]", '[1, 2]', '["   "]'])
def test_lineas_del_navegador_invalidas_se_rechazan(docente, lineas_ocr):
    r = subir_con_lineas(docente, lineas_ocr)
    assert r.status_code == 422, r.text


def test_demasiadas_lineas_del_navegador_se_rechazan(docente):
    import json

    r = subir_con_lineas(docente, json.dumps(["Asignatura:"] * 401))
    assert r.status_code == 422, r.text


def test_sin_lineas_del_navegador_el_servidor_sigue_leyendo(docente, monkeypatch):
    monkeypatch.setattr("app.lectura.tesseract_disponible", lambda: False)
    monkeypatch.setattr("app.lectura.obtener_proveedor", lambda *_, **__: ProveedorFalso())
    r = subir(docente, "escaneado.png", png_con_texto())
    assert r.status_code == 201, r.text
    assert r.json()["origen"] == "ia"
