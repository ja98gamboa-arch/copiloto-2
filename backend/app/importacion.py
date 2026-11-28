"""Lectura, validación y detección de duplicados para importar listas de alumnos.

Todas las funciones de este módulo son puras: no tocan la base de datos.
El router decide qué guardar a partir de lo que devuelven.
"""

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field

import openpyxl

MAX_FILAS = 500
MAX_BYTES = 5 * 1024 * 1024
FORMATOS = (".xlsx", ".csv")

CAMPOS = ("nombre", "apellidos", "matricula")
OBLIGATORIOS = ("nombre", "apellidos")

# Nombres de columna que se reconocen automáticamente, ya normalizados.
SINONIMOS = {
    "nombre": ("nombre", "nombres", "name", "nombre del alumno"),
    "apellidos": ("apellidos", "apellido", "apellidos del alumno"),
    "matricula": ("matricula", "numero de control", "no control", "num control", "clave"),
}


class ErrorImportacion(Exception):
    """Error que se muestra al usuario tal cual (archivo inválido, columnas faltantes, etc.)."""


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos y con espacios simples. Sirve para comparar encabezados y nombres."""
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", sin_acentos.replace("_", " ")).strip().lower()


def leer_archivo(nombre: str, contenido: bytes) -> tuple[list[str], list[dict]]:
    """Devuelve (encabezados, filas). Cada fila es un dict encabezado -> texto."""
    if len(contenido) > MAX_BYTES:
        raise ErrorImportacion("El archivo supera 5 MB. Divídalo en archivos más pequeños.")
    extension = nombre.lower()
    if extension.endswith(".xlsx"):
        encabezados, filas = _leer_xlsx(contenido)
    elif extension.endswith(".csv"):
        encabezados, filas = _leer_csv(contenido)
    else:
        raise ErrorImportacion("Formato no permitido. Use un archivo .xlsx o .csv.")

    if not encabezados:
        raise ErrorImportacion("El archivo no tiene encabezados en la primera fila.")
    if len(filas) > MAX_FILAS:
        raise ErrorImportacion(f"El archivo tiene más de {MAX_FILAS} filas. Divídalo en partes.")
    return encabezados, filas


def _leer_xlsx(contenido: bytes) -> tuple[list[str], list[dict]]:
    try:
        libro = openpyxl.load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl lanza varias excepciones distintas para archivos corruptos
        raise ErrorImportacion("No se pudo leer el archivo Excel. Verifique que no esté dañado.") from exc
    hoja = libro.active
    filas_crudas = list(hoja.iter_rows(values_only=True))
    libro.close()
    if not filas_crudas:
        return [], []
    encabezados = [str(h).strip() if h is not None else "" for h in filas_crudas[0]]
    filas = []
    for fila in filas_crudas[1:]:
        filas.append({
            encabezados[i]: ("" if valor is None else str(valor).strip())
            for i, valor in enumerate(fila)
            if i < len(encabezados) and encabezados[i]
        })
    return [h for h in encabezados if h], filas


def _leer_csv(contenido: bytes) -> tuple[list[str], list[dict]]:
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ErrorImportacion("El CSV debe estar guardado en UTF-8.") from exc
    primera_linea = texto.splitlines()[0] if texto.strip() else ""
    separador = ";" if primera_linea.count(";") > primera_linea.count(",") else ","
    lector = csv.DictReader(io.StringIO(texto), delimiter=separador)
    encabezados = [h.strip() for h in (lector.fieldnames or []) if h and h.strip()]
    filas = [
        {k.strip(): (v or "").strip() for k, v in fila.items() if k and k.strip()}
        for fila in lector
    ]
    return encabezados, filas


def sugerir_mapeo(encabezados: list[str]) -> dict[str, str | None]:
    """Propone qué columna corresponde a cada campo, comparando nombres normalizados."""
    por_normalizado = {normalizar(h): h for h in encabezados}
    mapeo: dict[str, str | None] = {}
    for campo in CAMPOS:
        mapeo[campo] = next(
            (por_normalizado[s] for s in SINONIMOS[campo] if s in por_normalizado),
            None,
        )
    return mapeo


@dataclass
class FilaAnalizada:
    numero: int
    datos: dict
    errores: list[str] = field(default_factory=list)
    duplicado: str | None = None  # None | "grupo" | "archivo"
    alumno_existente_id: int | None = None

    @property
    def valida(self) -> bool:
        return not self.errores


def validar_mapeo(mapeo: dict[str, str | None], encabezados: list[str]) -> None:
    for campo in OBLIGATORIOS:
        if not mapeo.get(campo):
            etiqueta = {"nombre": "nombre", "apellidos": "apellidos"}[campo]
            raise ErrorImportacion(f"Falta asignar la columna de {etiqueta}.")
    for campo, columna in mapeo.items():
        if columna and columna not in encabezados:
            raise ErrorImportacion(f"La columna «{columna}» no existe en el archivo.")


def _clave_nombre(nombre: str, apellidos: str) -> tuple[str, str]:
    return normalizar(nombre), normalizar(apellidos)


def analizar(
    filas: list[dict],
    mapeo: dict[str, str | None],
    existentes: list[dict],
) -> list[FilaAnalizada]:
    """Valida cada fila y marca duplicados.

    existentes: lista de dicts con id, nombre, apellidos, matricula de los alumnos ya registrados en el grupo.
    """
    por_matricula = {}
    por_nombre = {}
    for alumno in existentes:
        if alumno["matricula"]:
            por_matricula[alumno["matricula"].upper()] = alumno["id"]
        por_nombre[_clave_nombre(alumno["nombre"], alumno["apellidos"])] = alumno["id"]

    vistos_archivo_matricula: set[str] = set()
    vistos_archivo_nombre: set[tuple[str, str]] = set()
    resultado: list[FilaAnalizada] = []

    for indice, fila in enumerate(filas, start=2):  # la fila 1 es el encabezado
        datos = {campo: (fila.get(mapeo[campo], "") if mapeo.get(campo) else "") for campo in CAMPOS}
        if not any(datos.values()):
            continue  # fila vacía: se ignora sin error

        errores = []
        nombre, apellidos, matricula = datos["nombre"], datos["apellidos"], datos["matricula"]
        if not nombre:
            errores.append("Falta el nombre.")
        elif len(nombre) > 80:
            errores.append("El nombre supera 80 caracteres.")
        if not apellidos:
            errores.append("Faltan los apellidos.")
        elif len(apellidos) > 80:
            errores.append("Los apellidos superan 80 caracteres.")
        if matricula and len(matricula) > 30:
            errores.append("La matrícula supera 30 caracteres.")
        if matricula and not re.fullmatch(r"[A-Za-z0-9_-]+", matricula):
            errores.append("La matrícula solo puede tener letras, números, guion o guion bajo.")

        analizada = FilaAnalizada(numero=indice, datos=datos, errores=errores)
        if analizada.valida:
            clave_mat = matricula.upper() if matricula else ""
            clave_nom = _clave_nombre(nombre, apellidos)
            if clave_mat and clave_mat in por_matricula:
                analizada.duplicado = "grupo"
                analizada.alumno_existente_id = por_matricula[clave_mat]
            elif clave_nom in por_nombre:
                analizada.duplicado = "grupo"
                analizada.alumno_existente_id = por_nombre[clave_nom]
            elif (clave_mat and clave_mat in vistos_archivo_matricula) or clave_nom in vistos_archivo_nombre:
                analizada.duplicado = "archivo"
            if clave_mat:
                vistos_archivo_matricula.add(clave_mat)
            vistos_archivo_nombre.add(clave_nom)
        resultado.append(analizada)
    return resultado


def plantilla(formato: str) -> tuple[bytes, str, str]:
    """Devuelve (contenido, nombre_de_archivo, tipo_mime) de la plantilla vacía."""
    encabezados = ["Nombre", "Apellidos", "Matrícula"]
    if formato == "csv":
        return ("﻿" + ",".join(encabezados) + "\n").encode("utf-8"), "plantilla_alumnos.csv", "text/csv"
    if formato == "xlsx":
        libro = openpyxl.Workbook()
        hoja = libro.active
        hoja.title = "Alumnos"
        hoja.append(encabezados)
        for celda in hoja[1]:
            celda.font = openpyxl.styles.Font(bold=True)
        hoja.column_dimensions["A"].width = 24
        hoja.column_dimensions["B"].width = 30
        hoja.column_dimensions["C"].width = 18
        salida = io.BytesIO()
        libro.save(salida)
        return (
            salida.getvalue(),
            "plantilla_alumnos.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    raise ErrorImportacion("Formato de plantilla no válido.")
