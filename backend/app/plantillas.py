"""Plantillas visuales para exportar y previsualizar la planeación.

Es la única fuente de colores, tipografías y estilos. La galería del frontend lee este mismo
catálogo para dibujar la vista previa, así que lo que se ve coincide con el DOCX y el PDF.

Las plantillas cambian la presentación, nunca el contenido.
PDF usa las fuentes estándar de ReportLab (Helvetica, Times, Courier); en Word cada plantilla
indica su tipografía, que Word muestra si está instalada.
"""

PLANTILLA_PREDETERMINADA = "institucional"

PLANTILLAS = {
    "institucional": {
        "nombre": "Institucional",
        "descripcion": "Formal, limpia y profesional. Encabezado con línea y tablas sólidas.",
        "color": {"principal": "1E3A5F", "acento": "B08D57", "suave": "EEF2F7", "texto": "1F2937"},
        "fuente_docx": "Arial", "familia_pdf": "Helvetica",
        "encabezado": "linea", "tabla": "solida", "margen": 1.0,
        "numerar_secciones": False, "numerar_paginas": True, "espaciado": "normal",
    },
    "minimalista": {
        "nombre": "Minimalista",
        "descripcion": "Sencilla, con espacios amplios y tipografía moderna.",
        "color": {"principal": "111827", "acento": "9CA3AF", "suave": "F9FAFB", "texto": "111827"},
        "fuente_docx": "Calibri", "familia_pdf": "Helvetica",
        "encabezado": "sobrio", "tabla": "rayas", "margen": 1.25,
        "numerar_secciones": False, "numerar_paginas": False, "espaciado": "amplio",
    },
    "academico": {
        "nombre": "Académico",
        "descripcion": "Organizada por secciones numeradas, con encabezados y apartados.",
        "color": {"principal": "0F4C5C", "acento": "E36414", "suave": "E8F1F2", "texto": "1F2933"},
        "fuente_docx": "Cambria", "familia_pdf": "Times",
        "encabezado": "banda", "tabla": "solida", "margen": 1.0,
        "numerar_secciones": True, "numerar_paginas": True, "espaciado": "normal",
    },
    "moderno": {
        "nombre": "Moderno",
        "descripcion": "Colores suaves, tarjetas y elementos visuales.",
        "color": {"principal": "6D28D9", "acento": "F472B6", "suave": "F5F3FF", "texto": "27272A"},
        "fuente_docx": "Segoe UI", "familia_pdf": "Helvetica",
        "encabezado": "tarjeta", "tabla": "tarjeta", "margen": 0.9,
        "numerar_secciones": False, "numerar_paginas": True, "espaciado": "normal",
    },
    "creativo": {
        "nombre": "Creativo",
        "descripcion": "Combinación de colores y elementos gráficos moderados.",
        "color": {"principal": "0E7490", "acento": "F59E0B", "suave": "ECFEFF", "texto": "164E63"},
        "fuente_docx": "Trebuchet MS", "familia_pdf": "Helvetica",
        "encabezado": "banda", "tabla": "rayas", "margen": 0.9,
        "numerar_secciones": False, "numerar_paginas": True, "espaciado": "normal",
    },
    "clasico": {
        "nombre": "Clásico",
        "descripcion": "Formato tradicional de planeación docente, con rejilla y tipografía serif.",
        "color": {"principal": "1F1F1F", "acento": "5C5C5C", "suave": "F2F2F2", "texto": "000000"},
        "fuente_docx": "Times New Roman", "familia_pdf": "Times",
        "encabezado": "sobrio", "tabla": "rejilla", "margen": 1.0,
        "numerar_secciones": True, "numerar_paginas": True, "espaciado": "compacto",
    },
}


def obtener(clave: str | None) -> dict:
    return PLANTILLAS[clave or PLANTILLA_PREDETERMINADA]


def catalogo() -> list[dict]:
    return [{"clave": clave, **plantilla} for clave, plantilla in PLANTILLAS.items()]
