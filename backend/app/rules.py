"""Reglas de negocio y excepciones del copiloto (RN-01 a RN-05).

Funciones puras: no leen base de datos ni llaman a la IA. Devuelven OK
o una Excepcion con su código EX-xx y el mensaje de salida del protocolo.
"""

from dataclasses import dataclass
from datetime import date

OK = "OK"

SECCIONES_OBLIGATORIAS = ["aprendizajes esperados", "inicio", "desarrollo", "cierre", "evaluación"]


@dataclass(frozen=True)
class Excepcion:
    codigo: str
    mensaje: str
    detalle: tuple = ()


def validar_estructura(secciones_detectadas: list[str]):
    """RN-01: la plantilla debe incluir todas las secciones obligatorias."""
    detectadas = {s.strip().lower() for s in secciones_detectadas}
    faltantes = [s for s in SECCIONES_OBLIGATORIAS if s not in detectadas]
    if faltantes:
        lista = ", ".join(f"«{s}»" for s in faltantes)
        return Excepcion(
            "EX-01",
            f"La plantilla cargada no incluye la(s) sección(es) {lista}. "
            "Adjunte la plantilla completa para continuar.",
            tuple(faltantes),
        )
    return OK


def consultar_tema(puntuacion_maxima: float, umbral: float = 0.5):
    """RN-02: si ningún fragmento del corpus supera el umbral, no se responde con conocimiento general."""
    if puntuacion_maxima < umbral:
        return Excepcion(
            "EX-02",
            "El tema consultado no aparece en las fuentes oficiales cargadas para este nivel. "
            "Puedo ayudarle con temas del programa vigente o con un libro de texto adicional.",
        )
    return OK


def verificar_coherencia(sesiones: list[date], festivos: set[date]):
    """RN-03: ninguna sesión puede caer en un día festivo sin confirmación del docente."""
    conflictos = tuple(d for d in sesiones if d in festivos)
    if conflictos:
        return Excepcion(
            "EX-03",
            "Se detectó un conflicto en el calendario: hay sesiones en días festivos. "
            "Confirme las fechas para continuar.",
            tuple(d.isoformat() for d in conflictos),
        )
    return OK


def validar_salida(modifica_plantilla: bool, aprobado_por_docente: bool):
    """RN-04: el formato oficial no se altera y ningún borrador se exporta sin aprobación."""
    if modifica_plantilla:
        return Excepcion(
            "EX-04A",
            "No es posible modificar el formato institucional. El documento se generará con la plantilla autorizada.",
        )
    if not aprobado_por_docente:
        return Excepcion("EX-04B", "El borrador debe ser aprobado por el docente antes de exportarse.")
    return OK


def solicitar_calificacion(tipo_solicitud: str):
    """RN-05: la IA no asigna calificaciones finales."""
    if tipo_solicitud == "CALIFICACION_FINAL":
        return Excepcion(
            "EX-05",
            "La calificación final es responsabilidad exclusiva del docente. "
            "Se usarán identificadores internos en lugar de nombres de alumnos.",
        )
    return OK
