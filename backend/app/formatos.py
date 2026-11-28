"""Formatos propios: detectar campos en DOCX y XLSX, mapearlos a la planeación y llenarlos.

El archivo original nunca se modifica: cada generación crea un documento nuevo.
La conservación del formato es de mejor esfuerzo; los campos reemplazados pierden su estilo.
"""

import io
import re
import unicodedata
import zipfile

import docx
import openpyxl

EXTENSIONES = {".docx": "docx", ".xlsx": "xlsx"}
TAMANO_MAXIMO = 5 * 1024 * 1024
DESCOMPRESION_MAXIMA = 50 * 1024 * 1024

CAMPOS_PLANEACION = {
    "titulo": "Título",
    "asignatura": "Asignatura",
    "grupo": "Grupo",
    "institucion": "Institución",
    "responsable": "Responsable",
    "temas": "Temas",
    "fecha_inicio": "Fecha de inicio",
    "fecha_fin": "Fecha de fin",
    "duracion_sesiones": "Duración (sesiones)",
    "proposito": "Propósito",
    "objetivos": "Objetivos",
    "aprendizajes_esperados": "Aprendizajes esperados",
    "contenidos": "Contenidos",
    "actividades_inicio": "Actividades de inicio",
    "actividades_desarrollo": "Actividades de desarrollo",
    "actividades_cierre": "Actividades de cierre",
    "recursos": "Recursos didácticos",
    "estrategias": "Estrategias de enseñanza",
    "criterios_evaluacion": "Criterios de evaluación",
    "instrumentos": "Instrumentos",
    "observaciones": "Observaciones",
    "adecuaciones": "Adecuaciones",
}

# Palabras clave de la etiqueta del formato -> campo de la planeación. Se revisa en este orden.
PALABRAS_CLAVE = [
    ("fecha de inicio", "fecha_inicio"), ("fecha inicio", "fecha_inicio"),
    ("fecha de fin", "fecha_fin"), ("fecha fin", "fecha_fin"), ("fecha de termino", "fecha_fin"),
    ("aprendizaje", "aprendizajes_esperados"),
    ("actividades de inicio", "actividades_inicio"), ("inicio", "actividades_inicio"),
    ("actividades de desarrollo", "actividades_desarrollo"), ("desarrollo", "actividades_desarrollo"),
    ("actividades de cierre", "actividades_cierre"), ("cierre", "actividades_cierre"),
    ("proposito", "proposito"), ("objetivo", "objetivos"), ("contenido", "contenidos"),
    ("recurso", "recursos"), ("estrategia", "estrategias"), ("criterio", "criterios_evaluacion"),
    ("instrumento", "instrumentos"), ("observacion", "observaciones"), ("adecuacion", "adecuaciones"),
    ("duracion", "duracion_sesiones"), ("tema", "temas"), ("titulo", "titulo"),
    ("asignatura", "asignatura"), ("materia", "asignatura"), ("grupo", "grupo"),
    ("institucion", "institucion"), ("escuela", "institucion"),
    ("docente", "responsable"), ("responsable", "responsable"), ("maestro", "responsable"),
]


def _normalizar(texto: str) -> str:
    sin_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sin_acentos.lower()).strip(" :.")


def mapeo_sugerido(etiqueta: str) -> str | None:
    norm = _normalizar(etiqueta)
    for clave, campo in PALABRAS_CLAVE:
        if clave in norm:
            return campo
    return None


def _es_etiqueta(texto: str) -> bool:
    limpio = texto.strip()
    return 2 <= len(limpio) <= 60 and limpio.endswith(":")


def validar_archivo(nombre: str, contenido: bytes) -> str:
    """Devuelve el tipo ('docx' o 'xlsx') o lanza ValueError con un mensaje para el usuario."""
    ext = next((e for e in EXTENSIONES if nombre.lower().endswith(e)), None)
    if ext is None:
        raise ValueError("Solo se aceptan archivos .docx, .xlsx, .pdf, .png o .jpg")
    if len(contenido) > TAMANO_MAXIMO:
        raise ValueError("El archivo es demasiado grande (máximo 5 MB)")
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as zf:
            if sum(i.file_size for i in zf.infolist()) > DESCOMPRESION_MAXIMA:
                raise ValueError("El archivo se descomprime a un tamaño demasiado grande")
    except zipfile.BadZipFile:
        raise ValueError("El archivo no es un documento de Office válido")
    return EXTENSIONES[ext]


def detectar_campos(contenido: bytes, tipo: str) -> list[dict]:
    """Busca etiquetas con espacio vacío junto a ellas. Devuelve la ubicación de cada campo."""
    campos: list[dict] = []
    if tipo == "docx":
        documento = docx.Document(io.BytesIO(contenido))
        for indice, parrafo in enumerate(documento.paragraphs):
            m = re.match(r"^(.{2,60}?):\s*(_{2,}|\.{3,})?\s*$", parrafo.text.strip())
            if m:
                campos.append({"etiqueta": m.group(1).strip(), "ubicacion": {"tipo": "parrafo", "indice": indice}})
        for t, tabla in enumerate(documento.tables):
            for r, fila in enumerate(tabla.rows):
                celdas = fila.cells
                for c in range(len(celdas) - 1):
                    etiqueta = celdas[c].text.strip()
                    if _es_etiqueta(etiqueta) and not celdas[c + 1].text.strip():
                        campos.append({
                            "etiqueta": etiqueta.rstrip(":").strip(),
                            "ubicacion": {"tipo": "celda", "tabla": t, "fila": r, "columna": c + 1},
                        })
    else:
        libro = openpyxl.load_workbook(io.BytesIO(contenido))
        for hoja in libro.worksheets:
            for fila in hoja.iter_rows():
                for celda in fila:
                    valor = celda.value
                    if not isinstance(valor, str) or not _es_etiqueta(valor):
                        continue
                    siguiente = hoja.cell(row=celda.row, column=celda.column + 1)
                    if siguiente.value in (None, ""):
                        campos.append({
                            "etiqueta": valor.strip().rstrip(":").strip(),
                            "ubicacion": {
                                "tipo": "celda",
                                "hoja": hoja.title,
                                "fila": siguiente.row,
                                "columna": siguiente.column,
                            },
                        })
    for n, campo in enumerate(campos, start=1):
        campo["id"] = f"c{n}"
        campo["campo_planeacion"] = mapeo_sugerido(campo["etiqueta"])
    return campos


def _texto(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, list):
        return "\n".join(str(v) for v in valor)
    return str(valor)


def valores_de_planeacion(p, responsable: str) -> dict[str, str]:
    actividades = p.actividades or {}
    return {
        "titulo": _texto(p.titulo),
        "asignatura": _texto(p.asignatura),
        "grupo": _texto(p.grupo.nombre),
        "institucion": _texto(p.grupo.institucion.nombre),
        "responsable": _texto(responsable),
        "temas": _texto(p.temas),
        "fecha_inicio": p.fecha_inicio.isoformat() if p.fecha_inicio else "",
        "fecha_fin": p.fecha_fin.isoformat() if p.fecha_fin else "",
        "duracion_sesiones": _texto(p.duracion_sesiones),
        "proposito": _texto(p.proposito),
        "objetivos": _texto(p.objetivos),
        "aprendizajes_esperados": _texto(p.aprendizajes_esperados),
        "contenidos": _texto(p.contenidos),
        "actividades_inicio": _texto(actividades.get("inicio", [])),
        "actividades_desarrollo": _texto(actividades.get("desarrollo", [])),
        "actividades_cierre": _texto(actividades.get("cierre", [])),
        "recursos": _texto(p.recursos),
        "estrategias": _texto(p.estrategias),
        "criterios_evaluacion": _texto(p.criterios_evaluacion),
        "instrumentos": _texto(p.instrumentos),
        "observaciones": _texto(p.observaciones),
        "adecuaciones": _texto(p.adecuaciones),
    }


def llenar(contenido: bytes, tipo: str, campos: list[dict], valores: dict[str, str]) -> bytes:
    """Escribe los valores en las ubicaciones del formato y devuelve el documento nuevo."""
    salida = io.BytesIO()
    if tipo == "docx":
        documento = docx.Document(io.BytesIO(contenido))
        for campo in campos:
            valor = valores.get(campo["id"], "")
            if not valor:
                continue
            ub = campo["ubicacion"]
            if ub["tipo"] == "parrafo":
                documento.paragraphs[ub["indice"]].text = f"{campo['etiqueta']}: {valor}"
            else:
                documento.tables[ub["tabla"]].rows[ub["fila"]].cells[ub["columna"]].text = valor
        documento.save(salida)
    else:
        libro = openpyxl.load_workbook(io.BytesIO(contenido))
        for campo in campos:
            valor = valores.get(campo["id"], "")
            if not valor:
                continue
            ub = campo["ubicacion"]
            celda = libro[ub["hoja"]].cell(row=ub["fila"], column=ub["columna"])
            celda.value = valor
        libro.save(salida)
    return salida.getvalue()
