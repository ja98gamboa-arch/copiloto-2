"""Dosificación de temas por grupo, con recálculo cuando se pierden días de clase.

Funciones puras: no leen base de datos. El router les pasa las fechas y los temas.

Decisiones de este módulo:
- Los temas se reparten en el orden de la planeación.
- Si la planeación tiene duracion_sesiones, ese total se reparte entre los temas
  (cada tema recibe al menos una sesión). Si no la tiene, cada tema vale una sesión.
- Las sesiones caen en los días de clase del grupo, dentro del periodo de la planeación.
- Un día perdido se quita de las fechas disponibles y todos los temas se recorren.
- Si no alcanzan las fechas, el tema queda marcado como fuera de periodo.
"""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class TemaDosificado:
    tema: str
    sesiones: int
    inicio: date | None
    fin: date | None
    fuera_de_periodo: bool


def fechas_de_clase(
    inicio: date, fin: date, dias_clase: list[int], perdidas: set[date]
) -> list[date]:
    """Días de clase entre inicio y fin (inclusive), sin los días perdidos. Lunes es 0."""
    dias = set(dias_clase)
    fechas: list[date] = []
    actual = inicio
    while actual <= fin:
        if actual.weekday() in dias and actual not in perdidas:
            fechas.append(actual)
        actual += timedelta(days=1)
    return fechas


def cuotas_de_sesiones(temas: list[str], duracion_sesiones: int | None) -> list[int]:
    """Cuántas sesiones necesita cada tema, en el mismo orden que la lista de temas."""
    n = len(temas)
    if n == 0:
        return []
    total = duracion_sesiones if duracion_sesiones and duracion_sesiones >= n else n
    base, resto = divmod(total, n)
    # Los primeros temas reciben una sesión extra si el total no se reparte exacto.
    return [base + 1 if i < resto else base for i in range(n)]


def dosificar(
    temas: list[str],
    duracion_sesiones: int | None,
    fechas: list[date],
) -> tuple[list[TemaDosificado], int]:
    """Asigna sesiones a los temas. Devuelve los temas y cuántas sesiones faltan."""
    cuotas = cuotas_de_sesiones(temas, duracion_sesiones)
    resultado: list[TemaDosificado] = []
    cursor = 0
    for tema, cuota in zip(temas, cuotas):
        bloque = fechas[cursor : cursor + cuota]
        resultado.append(
            TemaDosificado(
                tema=tema,
                sesiones=cuota,
                inicio=bloque[0] if bloque else None,
                fin=bloque[-1] if bloque else None,
                fuera_de_periodo=len(bloque) < cuota,
            )
        )
        cursor += cuota
    faltan = max(0, sum(cuotas) - len(fechas))
    return resultado, faltan
