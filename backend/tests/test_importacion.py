import io

import openpyxl
import pytest

from app import importacion


def xlsx_bytes(filas):
    libro = openpyxl.Workbook()
    hoja = libro.active
    for fila in filas:
        hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def test_sugiere_columnas_por_nombre_sin_acentos():
    mapeo = importacion.sugerir_mapeo(["Nombre", "Apellidos", "Matrícula"])
    assert mapeo == {"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"}


def test_lee_csv_con_punto_y_coma_y_bom():
    contenido = "﻿Nombre;Apellidos;Matrícula\nAna;López;A001\n".encode("utf-8")
    encabezados, filas = importacion.leer_archivo("lista.csv", contenido)
    assert encabezados == ["Nombre", "Apellidos", "Matrícula"]
    assert filas == [{"Nombre": "Ana", "Apellidos": "López", "Matrícula": "A001"}]


def test_lee_xlsx_y_convierte_numeros_a_texto():
    contenido = xlsx_bytes([["Nombre", "Apellidos", "Matrícula"], ["Luis", "Pérez", 1234]])
    encabezados, filas = importacion.leer_archivo("lista.xlsx", contenido)
    assert encabezados == ["Nombre", "Apellidos", "Matrícula"]
    assert filas[0]["Matrícula"] == "1234"


def test_rechaza_formato_no_permitido():
    with pytest.raises(importacion.ErrorImportacion, match="Formato no permitido"):
        importacion.leer_archivo("lista.txt", b"nombre,apellidos")


def test_rechaza_mas_de_500_filas():
    lineas = "Nombre,Apellidos\n" + "".join(f"A{i},B{i}\n" for i in range(501))
    with pytest.raises(importacion.ErrorImportacion, match="más de 500"):
        importacion.leer_archivo("lista.csv", lineas.encode("utf-8"))


def test_marca_errores_por_fila():
    filas = [
        {"Nombre": "", "Apellidos": "Gómez", "Matrícula": ""},
        {"Nombre": "Ana", "Apellidos": "López", "Matrícula": "A 01!"},
        {"Nombre": "Luis", "Apellidos": "Pérez", "Matrícula": ""},
    ]
    mapeo = {"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"}
    analizadas = importacion.analizar(filas, mapeo, existentes=[])
    assert [f.numero for f in analizadas] == [2, 3, 4]
    assert "Falta el nombre." in analizadas[0].errores
    assert any("letras, números" in e for e in analizadas[1].errores)
    assert analizadas[2].valida


def test_detecta_duplicado_contra_el_grupo_por_matricula_o_nombre():
    existentes = [{"id": 7, "nombre": "Ana", "apellidos": "López", "matricula": "A001"}]
    filas = [
        {"Nombre": "Otra", "Apellidos": "Persona", "Matrícula": "a001"},
        {"Nombre": "ana", "Apellidos": "LÓPEZ", "Matrícula": ""},
    ]
    mapeo = {"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"}
    analizadas = importacion.analizar(filas, mapeo, existentes)
    assert analizadas[0].duplicado == "grupo" and analizadas[0].alumno_existente_id == 7
    assert analizadas[1].duplicado == "grupo" and analizadas[1].alumno_existente_id == 7


def test_detecta_duplicado_dentro_del_mismo_archivo():
    filas = [
        {"Nombre": "Luis", "Apellidos": "Pérez", "Matrícula": ""},
        {"Nombre": "Luis", "Apellidos": "Pérez", "Matrícula": ""},
    ]
    mapeo = {"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"}
    analizadas = importacion.analizar(filas, mapeo, existentes=[])
    assert analizadas[0].duplicado is None
    assert analizadas[1].duplicado == "archivo"


def test_ignora_filas_vacias():
    filas = [{"Nombre": "", "Apellidos": "", "Matrícula": ""}, {"Nombre": "Ana", "Apellidos": "López", "Matrícula": ""}]
    mapeo = {"nombre": "Nombre", "apellidos": "Apellidos", "matricula": "Matrícula"}
    analizadas = importacion.analizar(filas, mapeo, existentes=[])
    assert len(analizadas) == 1 and analizadas[0].numero == 3


def test_plantillas_se_generan_sin_datos_de_ejemplo():
    contenido, nombre, _ = importacion.plantilla("xlsx")
    libro = openpyxl.load_workbook(io.BytesIO(contenido))
    filas = list(libro.active.iter_rows(values_only=True))
    assert nombre == "plantilla_alumnos.xlsx"
    assert filas == [("Nombre", "Apellidos", "Matrícula")]

    csv_bytes, nombre_csv, _ = importacion.plantilla("csv")
    assert nombre_csv == "plantilla_alumnos.csv"
    assert csv_bytes.decode("utf-8-sig").strip() == "Nombre,Apellidos,Matrícula"
