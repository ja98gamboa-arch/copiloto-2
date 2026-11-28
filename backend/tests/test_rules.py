from datetime import date

from app.rules import (
    OK,
    consultar_tema,
    solicitar_calificacion,
    validar_estructura,
    validar_salida,
    verificar_coherencia,
)

SECCIONES = ["Aprendizajes esperados", "Inicio", "Desarrollo", "Cierre", "Evaluación"]


def test_rn01_plantilla_completa_pasa():
    assert validar_estructura(SECCIONES) == OK


def test_rn01_falta_seccion_emite_ex01():
    resultado = validar_estructura(["Inicio", "Desarrollo", "Cierre", "Evaluación"])
    assert resultado.codigo == "EX-01"
    assert resultado.detalle == ("aprendizajes esperados",)


def test_rn02_tema_sin_coincidencia_emite_ex02():
    assert consultar_tema(0.2).codigo == "EX-02"
    assert consultar_tema(0.9) == OK


def test_rn03_sesion_en_festivo_emite_ex03():
    sesiones = [date(2026, 11, 20), date(2026, 11, 23)]
    festivos = {date(2026, 11, 20)}
    resultado = verificar_coherencia(sesiones, festivos)
    assert resultado.codigo == "EX-03"
    assert resultado.detalle == ("2026-11-20",)


def test_rn03_sin_conflictos_pasa():
    assert verificar_coherencia([date(2026, 11, 23)], {date(2026, 12, 25)}) == OK


def test_rn04_modificar_formato_emite_ex04a():
    assert validar_salida(modifica_plantilla=True, aprobado_por_docente=True).codigo == "EX-04A"


def test_rn04_exportar_sin_aprobacion_emite_ex04b():
    assert validar_salida(modifica_plantilla=False, aprobado_por_docente=False).codigo == "EX-04B"


def test_rn04_exportacion_valida_pasa():
    assert validar_salida(modifica_plantilla=False, aprobado_por_docente=True) == OK


def test_rn05_calificacion_final_emite_ex05():
    assert solicitar_calificacion("CALIFICACION_FINAL").codigo == "EX-05"
    assert solicitar_calificacion("RETROALIMENTACION") == OK
