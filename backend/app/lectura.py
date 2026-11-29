"""Lectura de formatos escaneados: PDF con texto, OCR con Tesseract y, como respaldo, la IA.

Orden de intento:
1. PDF con texto seleccionable (no necesita OCR).
2. OCR con Tesseract en el servidor (opción principal, nada sale del servidor).
3. Transcripción con la IA, solo si el OCR no está disponible o no obtiene texto.

Lo que se lee se convierte en un DOCX; a partir de ahí se usan los campos, la vista previa y la edición.
"""

import base64
import io
import os
import re
import shutil
import subprocess
import tempfile

import docx
import pypdfium2 as pdfium
from PIL import Image

from .ai.provider import IAError, SinProveedor, obtener_proveedor

EXTENSIONES_ESCANEADAS = {"pdf", "png", "jpg", "jpeg"}
TAMANO_ESCANEO = 15 * 1024 * 1024
MAX_PAGINAS = 5
TIEMPO_OCR_SEGUNDOS = 90

PROMPT_TRANSCRIPCION = (
    "Transcribe todo el texto de esta página de un formato de planeación. "
    "Conserva cada línea en su orden. Escribe las etiquetas con dos puntos y "
    "representa los espacios para llenar con guiones bajos. "
    "Responde solo con el texto, sin explicaciones."
)


class LecturaError(Exception):
    """No se pudo leer el documento por ninguna vía."""


def tesseract_disponible() -> bool:
    ruta = shutil.which("tesseract")
    if not ruta:
        return False
    try:
        salida = subprocess.run([ruta, "--list-langs"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "spa" in (salida.stdout + salida.stderr).split()


def _texto_de_pdf(contenido: bytes) -> list[str]:
    pdf = pdfium.PdfDocument(contenido)
    lineas: list[str] = []
    try:
        for i in range(min(len(pdf), MAX_PAGINAS)):
            texto = pdf[i].get_textpage().get_text_range()
            lineas += [linea.strip() for linea in texto.splitlines() if linea.strip()]
    finally:
        pdf.close()
    return lineas


def _imagenes_de_pdf(contenido: bytes) -> list[bytes]:
    pdf = pdfium.PdfDocument(contenido)
    imagenes: list[bytes] = []
    try:
        for i in range(min(len(pdf), MAX_PAGINAS)):
            pagina = pdf[i].render(scale=2).to_pil()
            buf = io.BytesIO()
            pagina.save(buf, "PNG")
            imagenes.append(buf.getvalue())
    finally:
        pdf.close()
    return imagenes


def _imagen_a_png(contenido: bytes) -> bytes:
    try:
        imagen = Image.open(io.BytesIO(contenido))
        imagen.load()
    except Exception as exc:
        raise LecturaError("La imagen no se pudo abrir") from exc
    buf = io.BytesIO()
    imagen.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def _ocr_png(png: bytes) -> list[str]:
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = os.path.join(carpeta, "pagina.png")
        with open(ruta, "wb") as f:
            f.write(png)
        try:
            salida = subprocess.run(
                ["tesseract", ruta, "stdout", "-l", "spa", "--psm", "6"],
                capture_output=True, text=True, timeout=TIEMPO_OCR_SEGUNDOS,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LecturaError("El OCR no terminó") from exc
    if salida.returncode != 0:
        raise LecturaError("El OCR no pudo leer la página")
    return [linea.strip() for linea in salida.stdout.splitlines() if linea.strip()]


def extraer_lineas(contenido: bytes, extension: str, usuario=None) -> tuple[list[str], str]:
    """Devuelve (líneas, origen). El origen es 'texto', 'ocr' o 'ia'."""
    if extension == "pdf":
        try:
            lineas = _texto_de_pdf(contenido)
            if lineas:
                return lineas, "texto"
            imagenes = _imagenes_de_pdf(contenido)
        except Exception as exc:
            raise LecturaError("El PDF no se pudo abrir. Verifique que no esté dañado.") from exc
    else:
        imagenes = [_imagen_a_png(contenido)]

    if tesseract_disponible():
        try:
            lineas = [linea for png in imagenes for linea in _ocr_png(png)]
            if lineas:
                return lineas, "ocr"
        except LecturaError:
            pass

    proveedor = obtener_proveedor(usuario)
    if not isinstance(proveedor, SinProveedor):
        try:
            lineas = []
            for png in imagenes:
                texto = proveedor.transcribir_imagen(png, PROMPT_TRANSCRIPCION)
                lineas += [linea.strip() for linea in texto.splitlines() if linea.strip()]
            if lineas:
                return lineas, "ia"
        except IAError:
            pass

    raise LecturaError("No pudimos leer el documento escaneado.")


_CONTROL_NO_PERMITIDO = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def docx_desde_lineas(lineas: list[str]) -> bytes:
    documento = docx.Document()
    for linea in lineas:
        # El texto de PDF y OCR puede traer saltos de página o bytes nulos que Word no acepta.
        limpia = _CONTROL_NO_PERMITIDO.sub("", linea)
        if limpia.strip():
            documento.add_paragraph(limpia)
    salida = io.BytesIO()
    documento.save(salida)
    return salida.getvalue()


def imagen_en_base64(png: bytes) -> str:
    return base64.b64encode(png).decode("ascii")
