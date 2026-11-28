"""Exportación de la planeación a DOCX y PDF con la plantilla elegida.

El contenido sale del documento redactado (ver redaccion.py). La plantilla cambia la presentación:
colores, tipografías, encabezado, tablas, márgenes, numeración y pie de página.
"""

import io
from xml.sax.saxutils import escape

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .plantillas import obtener
from .redaccion import documento_actual

FUENTES_PDF = {
    "Helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique"),
    "Times": ("Times-Roman", "Times-Bold", "Times-Italic"),
}

INTERLINEADO_DOCX = {"amplio": 1.6, "normal": 1.25, "compacto": 1.0}
INTERLINEADO_PDF = {"amplio": 16, "normal": 13.5, "compacto": 11.5}
COLOR_PENDIENTE_DOCX = "B45309"
COLOR_PENDIENTE_PDF = "#B45309"


def _numerar(documento_secciones: list[dict], numerar: bool) -> list[tuple[str, dict]]:
    """Devuelve (título visible, sección). Con numeración, cada sección lleva su número."""
    salida = []
    contador = 0
    for seccion in documento_secciones:
        if numerar and seccion["clave"] != "datos":
            contador += 1
            salida.append((f"{contador}. {seccion['titulo']}", seccion))
        else:
            salida.append((seccion["titulo"], seccion))
    return salida


def _es_actividades(seccion: dict) -> bool:
    return seccion["clave"] == "actividades"


# ---------- DOCX ----------

def _sombrear(celda, color: str) -> None:
    propiedades = celda._tc.get_or_add_tcPr()
    sombra = OxmlElement("w:shd")
    sombra.set(qn("w:val"), "clear")
    sombra.set(qn("w:color"), "auto")
    sombra.set(qn("w:fill"), color)
    propiedades.append(sombra)


def _borde_inferior(parrafo, color: str) -> None:
    propiedades = parrafo._p.get_or_add_pPr()
    borde = OxmlElement("w:pBdr")
    inferior = OxmlElement("w:bottom")
    inferior.set(qn("w:val"), "single")
    inferior.set(qn("w:sz"), "12")
    inferior.set(qn("w:space"), "4")
    inferior.set(qn("w:color"), color)
    borde.append(inferior)
    propiedades.append(borde)


def _campo_pagina(parrafo) -> None:
    campo = OxmlElement("w:fldSimple")
    campo.set(qn("w:instr"), "PAGE")
    parrafo._p.append(campo)


def _color_texto(run, color: str) -> None:
    run.font.color.rgb = RGBColor.from_string(color)


def _encabezado_docx(documento, titulo: str, plantilla: dict) -> None:
    c = plantilla["color"]
    estilo = plantilla["encabezado"]
    if estilo in ("banda", "tarjeta"):
        tabla = documento.add_table(rows=1, cols=1)
        tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
        celda = tabla.rows[0].cells[0]
        celda.text = titulo
        corrida = celda.paragraphs[0].runs[0]
        corrida.font.name = plantilla["fuente_docx"]
        corrida.font.size = Pt(18)
        corrida.bold = True
        if estilo == "banda":
            _sombrear(celda, c["principal"])
            corrida.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        else:
            _sombrear(celda, c["suave"])
            _color_texto(corrida, c["principal"])
        documento.add_paragraph()
        return
    parrafo = documento.add_paragraph()
    corrida = parrafo.add_run(titulo)
    corrida.font.name = plantilla["fuente_docx"]
    corrida.font.size = Pt(18)
    corrida.bold = True
    _color_texto(corrida, c["principal"])
    if estilo == "linea":
        _borde_inferior(parrafo, c["acento"])


def _titulo_seccion_docx(documento, titulo: str, plantilla: dict) -> None:
    parrafo = documento.add_paragraph()
    parrafo.paragraph_format.space_before = Pt(12)
    parrafo.paragraph_format.keep_with_next = True
    corrida = parrafo.add_run(titulo)
    corrida.bold = True
    corrida.font.size = Pt(12.5)
    corrida.font.name = plantilla["fuente_docx"]
    _color_texto(corrida, plantilla["color"]["principal"])


def _tabla_docx(documento, filas: list[list[str]], plantilla: dict, con_cabecera: bool) -> None:
    c = plantilla["color"]
    estilo = plantilla["tabla"]
    tabla = documento.add_table(rows=0, cols=len(filas[0]))
    if estilo in ("solida", "rejilla", "rayas"):
        tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    for indice, fila in enumerate(filas):
        cabecera = con_cabecera and indice == 0
        celdas = tabla.add_row().cells
        for j, texto in enumerate(fila):
            celdas[j].text = texto
            for parrafo in celdas[j].paragraphs:
                for corrida in parrafo.runs:
                    corrida.font.name = plantilla["fuente_docx"]
                    corrida.font.size = Pt(9.5)
                    _color_texto(corrida, c["texto"])
                    if cabecera or (j == 0 and not con_cabecera):
                        corrida.bold = True
            if cabecera and estilo == "solida":
                _sombrear(celdas[j], c["principal"])
                for parrafo in celdas[j].paragraphs:
                    for corrida in parrafo.runs:
                        corrida.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            elif cabecera and estilo in ("rayas", "rejilla"):
                _sombrear(celdas[j], c["suave"])
            elif estilo == "tarjeta":
                _sombrear(celdas[j], c["suave"])
            elif estilo == "rayas" and indice % 2 == 0:
                _sombrear(celdas[j], "FAFAFA")
            if j == 0 and not con_cabecera and estilo in ("solida", "rejilla", "rayas"):
                _sombrear(celdas[j], c["suave"])
    documento.add_paragraph()


def _contenido_docx(documento, seccion: dict, titulo: str, plantilla: dict) -> None:
    _titulo_seccion_docx(documento, titulo, plantilla)
    for texto in seccion["parrafos"]:
        documento.add_paragraph(texto)
    for item in seccion["items"]:
        documento.add_paragraph(item, style="List Bullet")
    if seccion["tabla"]:
        _tabla_docx(documento, seccion["tabla"], plantilla, con_cabecera=_es_actividades(seccion))
    if seccion["pendientes"]:
        parrafo = documento.add_paragraph()
        for pendiente in seccion["pendientes"]:
            corrida = parrafo.add_run(f"Pendiente: {pendiente}   ")
            corrida.italic = True
            _color_texto(corrida, COLOR_PENDIENTE_DOCX)


def exportar_docx(p, responsable: str, plantilla_clave: str | None = None, modo: str = "manual", guardado: dict | None = None, extra: list | None = None, usuario=None) -> bytes:
    plantilla = obtener(plantilla_clave)
    resultado = documento_actual(p, responsable, modo, guardado, usuario)
    documento = docx.Document()

    for seccion_doc in documento.sections:
        seccion_doc.left_margin = seccion_doc.right_margin = Inches(plantilla["margen"])
        seccion_doc.top_margin = seccion_doc.bottom_margin = Inches(plantilla["margen"])

    normal = documento.styles["Normal"]
    normal.font.name = plantilla["fuente_docx"]
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(plantilla["color"]["texto"])
    normal.paragraph_format.line_spacing = INTERLINEADO_DOCX[plantilla["espaciado"]]
    normal.paragraph_format.space_after = Pt(4)

    _encabezado_docx(documento, p.titulo, plantilla)
    if resultado["aviso"] and resultado["modo"] == "ia":
        aviso = documento.add_paragraph()
        corrida = aviso.add_run(resultado["aviso"])
        corrida.italic = True
        corrida.font.size = Pt(9)

    numerar = plantilla["numerar_secciones"]
    for titulo, seccion in _numerar(resultado["secciones"] + (extra or []), numerar):
        if seccion["clave"] == "datos":
            _titulo_seccion_docx(documento, "Datos generales", plantilla)
            _tabla_docx(documento, seccion["tabla"], plantilla, con_cabecera=False)
            continue
        _contenido_docx(documento, seccion, titulo, plantilla)

    pie = documento.sections[0].footer.paragraphs[0]
    pie.text = "Generado con Copiloto Pedagógico. Revise el contenido antes de usarlo."
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for corrida in pie.runs:
        corrida.font.size = Pt(8.5)
        _color_texto(corrida, plantilla["color"]["acento"])
    if plantilla["numerar_paginas"]:
        numero = documento.sections[0].footer.add_paragraph()
        numero.alignment = WD_ALIGN_PARAGRAPH.CENTER
        numero.add_run("Página ")
        _campo_pagina(numero)

    salida = io.BytesIO()
    documento.save(salida)
    return salida.getvalue()


# ---------- PDF ----------

def _estilos_pdf(plantilla: dict) -> dict:
    fuente, negrita, cursiva = FUENTES_PDF[plantilla["familia_pdf"]]
    c = plantilla["color"]
    base = getSampleStyleSheet()
    interlineado = INTERLINEADO_PDF[plantilla["espaciado"]]
    return {
        "titulo": ParagraphStyle("Titulo", parent=base["Heading1"], fontName=negrita, fontSize=18, leading=22,
                                 spaceAfter=10, textColor=colors.HexColor("#" + c["principal"])),
        "seccion": ParagraphStyle("Seccion", parent=base["Heading2"], fontName=negrita, fontSize=12.5, leading=16,
                                  spaceBefore=12, spaceAfter=4, keepWithNext=1, textColor=colors.HexColor("#" + c["principal"])),
        "cuerpo": ParagraphStyle("Cuerpo", parent=base["BodyText"], fontName=fuente, fontSize=10, leading=interlineado,
                                 textColor=colors.HexColor("#" + c["texto"])),
        "celda": ParagraphStyle("Celda", parent=base["BodyText"], fontName=fuente, fontSize=9.5, leading=12,
                                textColor=colors.HexColor("#" + c["texto"])),
        "celda_negrita": ParagraphStyle("CeldaNegrita", parent=base["BodyText"], fontName=negrita, fontSize=9.5, leading=12,
                                        textColor=colors.HexColor("#" + c["texto"])),
        "celda_cabecera": ParagraphStyle("CeldaCabecera", parent=base["BodyText"], fontName=negrita, fontSize=9.5,
                                         leading=12, textColor=colors.white),
        "pendiente": ParagraphStyle("Pendiente", parent=base["BodyText"], fontName=cursiva, fontSize=9.5, leading=12,
                                    textColor=colors.HexColor(COLOR_PENDIENTE_PDF)),
        "cursiva": ParagraphStyle("Cursiva", parent=base["BodyText"], fontName=cursiva, fontSize=9, leading=11,
                                  textColor=colors.HexColor("#" + c["texto"])),
        "fuente": fuente,
        "negrita": negrita,
    }


def _texto(valor: str) -> str:
    return escape(valor).replace("\n", "<br/>")


def _encabezado_pdf(titulo: str, plantilla: dict, estilos: dict, ancho: float) -> list:
    c = plantilla["color"]
    estilo = plantilla["encabezado"]
    if estilo in ("banda", "tarjeta"):
        fondo = c["principal"] if estilo == "banda" else c["suave"]
        texto_color = colors.white if estilo == "banda" else colors.HexColor("#" + c["principal"])
        celda = ParagraphStyle("Banda", parent=estilos["titulo"], textColor=texto_color, spaceAfter=0)
        tabla = Table([[Paragraph(_texto(titulo), celda)]], colWidths=[ancho])
        tabla.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#" + fondo)),
            ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        return [tabla, Spacer(1, 10)]
    elementos = [Paragraph(_texto(titulo), estilos["titulo"])]
    if estilo == "linea":
        elementos.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#" + c["acento"]), spaceAfter=8))
    return elementos


def _tabla_pdf(filas: list[list[str]], plantilla: dict, estilos: dict, con_cabecera: bool, ancho: float) -> Table:
    c = plantilla["color"]
    estilo = plantilla["tabla"]
    principal = colors.HexColor("#" + c["principal"])
    suave = colors.HexColor("#" + c["suave"])
    acento = colors.HexColor("#" + c["acento"])
    datos = []
    for indice, fila in enumerate(filas):
        cabecera = con_cabecera and indice == 0
        celdas = []
        for j, texto in enumerate(fila):
            if cabecera:
                estilo_celda = estilos["celda_cabecera"]
            elif j == 0 and not con_cabecera:
                estilo_celda = estilos["celda_negrita"]
            else:
                estilo_celda = estilos["celda"]
            celdas.append(Paragraph(_texto(texto), estilo_celda))
        datos.append(celdas)
    columnas = [ancho * 0.25, ancho * 0.75] if len(filas[0]) == 2 else None
    tabla = Table(datos, colWidths=columnas, repeatRows=1 if con_cabecera else 0)
    comandos = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]
    if estilo == "solida":
        comandos += [("GRID", (0, 0), (-1, -1), 0.5, acento)]
        if con_cabecera:
            comandos.append(("BACKGROUND", (0, 0), (-1, 0), principal))
        if not con_cabecera:
            comandos.append(("BACKGROUND", (0, 0), (0, -1), suave))
    elif estilo == "rejilla":
        comandos += [("GRID", (0, 0), (-1, -1), 0.8, colors.black)]
        if not con_cabecera:
            comandos.append(("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F2F2F2")))
    elif estilo == "rayas":
        comandos += [("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB"))]
        if con_cabecera:
            comandos.append(("BACKGROUND", (0, 0), (-1, 0), suave))
        else:
            comandos.append(("BACKGROUND", (0, 0), (0, -1), suave))
    else:  # tarjeta
        comandos.append(("BACKGROUND", (0, 0), (-1, -1), suave))
        comandos.append(("LINEBELOW", (0, 0), (-1, -1), 4, colors.white))
    tabla.setStyle(TableStyle(comandos))
    return tabla


def _contenido_pdf(seccion: dict, titulo: str, plantilla: dict, estilos: dict, ancho: float) -> list:
    elementos = [Paragraph(_texto(titulo), estilos["seccion"])]
    for texto in seccion["parrafos"]:
        elementos.append(Paragraph(_texto(texto), estilos["cuerpo"]))
    for item in seccion["items"]:
        elementos.append(Paragraph("• " + _texto(item), estilos["cuerpo"]))
    if seccion["tabla"]:
        elementos.append(_tabla_pdf(seccion["tabla"], plantilla, estilos, _es_actividades(seccion), ancho))
    if seccion["pendientes"]:
        texto = "   ".join(f"Pendiente: {p}" for p in seccion["pendientes"])
        elementos.append(Paragraph(_texto(texto), estilos["pendiente"]))
    elementos.append(Spacer(1, 4))
    return elementos


def exportar_pdf(p, responsable: str, plantilla_clave: str | None = None, modo: str = "manual", guardado: dict | None = None, extra: list | None = None, usuario=None) -> bytes:
    plantilla = obtener(plantilla_clave)
    resultado = documento_actual(p, responsable, modo, guardado, usuario)
    estilos = _estilos_pdf(plantilla)
    margen = plantilla["margen"] * inch
    ancho = letter[0] - 2 * margen
    c = plantilla["color"]
    numerar_paginas = plantilla["numerar_paginas"]

    historia = _encabezado_pdf(p.titulo, plantilla, estilos, ancho)
    if resultado["modo"] == "ia" and resultado["aviso"]:
        historia.append(Paragraph(_texto(resultado["aviso"]), estilos["cursiva"]))
        historia.append(Spacer(1, 4))

    numerar = plantilla["numerar_secciones"]
    for titulo, seccion in _numerar(resultado["secciones"] + (extra or []), numerar):
        if seccion["clave"] == "datos":
            historia.append(Paragraph("Datos generales", estilos["seccion"]))
            historia.append(_tabla_pdf(seccion["tabla"], plantilla, estilos, con_cabecera=False, ancho=ancho))
            historia.append(Spacer(1, 4))
            continue
        historia += _contenido_pdf(seccion, titulo, plantilla, estilos, ancho)

    pie_texto = "Generado con Copiloto Pedagógico. Revise el contenido antes de usarlo."
    fuente = estilos["fuente"]

    def dibujar_pie(lienzo, documento):
        lienzo.saveState()
        lienzo.setFont(fuente, 8)
        lienzo.setFillColor(colors.HexColor("#" + c["acento"]))
        lienzo.drawCentredString(letter[0] / 2, 0.45 * inch, pie_texto)
        if numerar_paginas:
            lienzo.drawRightString(letter[0] - margen, 0.45 * inch - 11, f"Página {documento.page}")
        lienzo.restoreState()

    salida = io.BytesIO()
    doc = SimpleDocTemplate(
        salida, pagesize=letter,
        leftMargin=margen, rightMargin=margen, topMargin=margen, bottomMargin=0.9 * inch,
        title=p.titulo, author="Copiloto Pedagógico",
    )
    doc.build(historia, onFirstPage=dibujar_pie, onLaterPages=dibujar_pie)
    return salida.getvalue()
