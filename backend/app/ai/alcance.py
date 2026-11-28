"""Alcance del asistente: solo atiende temas de Copiloto Pedagógico y planeación didáctica.

El modelo indica si la pregunta está en alcance. El servidor decide qué se muestra:
si la respuesta no se puede interpretar, se trata como fuera de alcance.
"""

import json
import re

MENSAJE_FUERA_DE_ALCANCE = (
    "Solo puedo ayudar con el uso de Copiloto Pedagógico y con la planeación didáctica. "
    "¿Tiene una duda de ese tipo?"
)

SISTEMA_ALCANCE = (
    "Eres el asistente del Copiloto Pedagógico. Solo atiendes dos tipos de preguntas: "
    "(1) cómo usar la aplicación (grupos, alumnos, actividades, evaluaciones, calificaciones, "
    "planeaciones, instituciones y cuentas), y (2) planeación didáctica para preescolar, primaria, "
    "secundaria y preparatoria. Cualquier otro tema queda fuera de alcance, incluso si es inofensivo. "
    "No asignes calificaciones finales ni inventes datos de alumnos o instituciones. "
    "Responde en español y devuelve SOLO un objeto JSON con esta forma: "
    '{"en_alcance": true o false, "respuesta": "texto de la respuesta o cadena vacía"}. '
    "Si la pregunta está fuera de alcance, pon en_alcance en false y respuesta en cadena vacía."
)


def interpretar_alcance(texto: str) -> tuple[bool, str]:
    """Devuelve (en_alcance, respuesta). Ante cualquier formato inesperado, fuera de alcance."""
    limpio = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip())
    try:
        datos = json.loads(limpio)
    except ValueError:
        return False, ""
    if not isinstance(datos, dict) or datos.get("en_alcance") is not True:
        return False, ""
    respuesta = datos.get("respuesta")
    if not isinstance(respuesta, str) or not respuesta.strip():
        return False, ""
    return True, respuesta.strip()
