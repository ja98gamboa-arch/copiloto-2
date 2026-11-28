"""Acciones de IA del editor de planeaciones.

Cada acción propone texto para un campo. Nada se guarda aquí: el docente acepta o rechaza
cada sugerencia en el editor. La IA no asigna calificaciones ni inventa datos institucionales.
"""

import json
import re
from dataclasses import dataclass

AGREGAR_LINEAS = "agregar_lineas"  # cada sugerencia se agrega como una línea nueva
AGREGAR_TEXTO = "agregar_texto"  # la sugerencia se agrega al final del texto
REEMPLAZAR = "reemplazar"  # la sugerencia sustituye el texto del campo

SISTEMA_PLANEACION = (
    "Eres el asistente de planeación didáctica del Copiloto Pedagógico. Responde en español. "
    "Tus sugerencias son borradores que el docente revisará y decidirá si usa. "
    "Respeta el nivel educativo, el grupo y la asignatura indicados. "
    "No asignes calificaciones, no inventes datos de la institución ni de alumnos reales. "
    "Responde únicamente con el formato que se te pida."
)

NOMBRES_CAMPO = {
    "proposito": "Propósito",
    "objetivos": "Objetivos",
    "aprendizajes_esperados": "Aprendizajes esperados",
    "contenidos": "Contenidos",
    "actividades_inicio": "Actividades de inicio",
    "actividades_desarrollo": "Actividades de desarrollo",
    "actividades_cierre": "Actividades de cierre",
    "estrategias": "Estrategias de enseñanza",
    "recursos": "Recursos didácticos",
    "criterios_evaluacion": "Criterios de evaluación",
    "instrumentos": "Instrumentos de evaluación",
    "observaciones": "Observaciones",
    "adecuaciones": "Adecuaciones",
}


@dataclass(frozen=True)
class Accion:
    id: str
    nombre: str
    modo: str
    requiere_texto: bool
    instruccion: str


def _redaccion() -> list[Accion]:
    return [
        Accion(
            "mejorar_redaccion", "Mejorar redacción", REEMPLAZAR, True,
            "Mejora la redacción del texto recibido conservando su sentido y el lenguaje apropiado al nivel educativo.",
        ),
        Accion(
            "ampliar", "Ampliar", REEMPLAZAR, True,
            "Amplía el texto recibido con más detalle, sin cambiar su sentido y sin agregar datos inventados.",
        ),
        Accion(
            "resumir", "Resumir", REEMPLAZAR, True,
            "Resume el texto recibido en una o dos oraciones, conservando las ideas principales.",
        ),
    ]


ACCIONES_POR_CAMPO: dict[str, list[Accion]] = {
    "proposito": [
        Accion("completar_proposito", "Completar propósito", AGREGAR_TEXTO, False,
               "Propón un propósito de 2 o 3 oraciones que describa qué lograrán los alumnos."),
        *_redaccion(),
    ],
    "objetivos": [
        Accion("proponer_objetivos", "Proponer objetivos", AGREGAR_TEXTO, False,
               "Propón de 2 a 3 objetivos de la clase, redactados en tercera persona y comenzando con un verbo en infinitivo."),
        *_redaccion(),
    ],
    "aprendizajes_esperados": [
        Accion("sugerir_aprendizajes", "Sugerir aprendizajes", AGREGAR_LINEAS, False,
               "Sugiere de 3 a 5 aprendizajes esperados concretos y observables."),
    ],
    "contenidos": [
        Accion("sugerir_contenidos", "Sugerir contenidos", AGREGAR_LINEAS, False,
               "Sugiere de 3 a 5 contenidos temáticos relacionados con el tema y la asignatura."),
    ],
    "actividades_inicio": [
        Accion("sugerir_actividades_inicio", "Desarrollar actividades", AGREGAR_LINEAS, False,
               "Propón de 2 a 3 actividades breves de inicio para activar conocimientos previos."),
    ],
    "actividades_desarrollo": [
        Accion("sugerir_actividades_desarrollo", "Desarrollar actividades", AGREGAR_LINEAS, False,
               "Propón de 3 a 4 actividades de desarrollo en una secuencia clara para construir el aprendizaje."),
    ],
    "actividades_cierre": [
        Accion("sugerir_actividades_cierre", "Desarrollar actividades", AGREGAR_LINEAS, False,
               "Propón de 2 a 3 actividades de cierre para verificar lo aprendido y reflexionar."),
    ],
    "estrategias": [
        Accion("sugerir_estrategias", "Sugerir estrategias", AGREGAR_TEXTO, False,
               "Propón de 2 a 3 estrategias de enseñanza adecuadas al nivel y a la asignatura, con una oración de explicación cada una."),
        *_redaccion(),
    ],
    "recursos": [
        Accion("sugerir_recursos", "Sugerir recursos", AGREGAR_LINEAS, False,
               "Sugiere de 3 a 5 recursos didácticos sencillos y accesibles para el grupo."),
    ],
    "criterios_evaluacion": [
        Accion("sugerir_criterios", "Sugerir criterios", AGREGAR_TEXTO, False,
               "Propón criterios de evaluación observables, relacionados con los aprendizajes esperados."),
        *_redaccion(),
    ],
    "instrumentos": [
        Accion("sugerir_instrumentos", "Sugerir instrumentos", AGREGAR_LINEAS, False,
               "Sugiere de 2 a 4 instrumentos de evaluación, como rúbrica, lista de cotejo o guía de observación."),
    ],
    "observaciones": _redaccion(),
    "adecuaciones": _redaccion(),
}


def acciones_publicas() -> dict:
    return {
        campo: [
            {"id": a.id, "nombre": a.nombre, "modo": a.modo, "requiere_texto": a.requiere_texto}
            for a in acciones
        ]
        for campo, acciones in ACCIONES_POR_CAMPO.items()
    }


def buscar_accion(campo: str, accion_id: str) -> Accion | None:
    for accion in ACCIONES_POR_CAMPO.get(campo, []):
        if accion.id == accion_id:
            return accion
    return None


def maximo_sugerencias(accion: Accion) -> int:
    if accion.modo == REEMPLAZAR:
        return 1
    if accion.modo == AGREGAR_TEXTO:
        return 3
    return 5


def construir_mensaje(contexto: dict, campo: str, accion: Accion, texto_actual: str) -> str:
    temas = ", ".join(contexto["temas"]) or "no especificados"
    partes = [
        f"Nivel educativo: {contexto['nivel']}",
        f"Grupo: {contexto['grupo']}",
        f"Institución: {contexto['institucion']}",
        f"Asignatura: {contexto['asignatura'] or 'no especificada'}",
        f"Título de la planeación: {contexto['titulo'] or 'sin título'}",
        f"Temas: {temas}",
        f"Sección: {NOMBRES_CAMPO.get(campo, campo)}",
        f"Tarea: {accion.instruccion}",
    ]
    if texto_actual.strip():
        partes.append(f"Texto actual de la sección:\n{texto_actual.strip()}")
    partes.append(
        "Responde solo con un arreglo JSON de cadenas en español, sin texto adicional. "
        f"Máximo {maximo_sugerencias(accion)} elementos."
    )
    return "\n".join(partes)


def interpretar(texto: str, accion: Accion) -> list[str]:
    limpio = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip())
    try:
        datos = json.loads(limpio)
    except ValueError:
        datos = [linea.strip(" -•*\t0123456789.)") for linea in limpio.splitlines()]
    if not isinstance(datos, list):
        datos = []
    sugerencias = [d.strip()[:600] for d in datos if isinstance(d, str) and d.strip()]
    return sugerencias[: maximo_sugerencias(accion)]
