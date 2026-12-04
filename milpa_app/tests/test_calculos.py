"""
Pruebas de los cálculos: deben dar las mismas cifras que la corrida de Rosa
documentada en la Fase 3.   Ejecutar con:   python -m pytest
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from milpa import calculos as calc  # noqa: E402
from milpa import sintesis  # noqa: E402


def test_ingresos_rosa():
    ing = calc.calcular_ingresos(calc.perfil_demo())
    assert ing["promedio_mensual"] == 10987
    assert ing["minimo_mensual"] == 7794
    assert ing["ahorro_mensual"] == 1294


def test_riesgo_rosa():
    r = calc.calcular_riesgo(calc.perfil_demo())
    assert r["perfil_riesgo"] == "conservador"
    assert r["horizonte_anios"] == 27


def test_escenarios_rosa():
    a = calc.analizar(calc.perfil_demo())
    esperado = {
        "Afore voluntaria": (324942, 429669, 613714),
        "PPR": (297922, 393063, 560362),
        "CETES": (273493, 360008, 512230),
        "Fondo de inversión": (251391, 330139, 468780),
    }
    for instrumento, (cons, base, opt) in esperado.items():
        rg = calc.rango_instrumento(a["escenarios"], instrumento)
        assert (rg["conservadora"], rg["base"], rg["optimista"]) == (cons, base, opt)
    assert a["orden_valido"]


def test_sin_afore_no_se_proyecta():
    p = calc.perfil_demo()
    p["tiene_cuenta_afore"] = False
    a = calc.analizar(p)
    assert calc.rango_instrumento(a["escenarios"], "Afore voluntaria") is None


def test_gastos_mayores_que_ingresos():
    p = calc.perfil_demo()
    p["gastos_fijos_mensuales"] = 12000
    assert calc.calcular_ingresos(p)["ahorro_mensual"] == 0


def test_faltantes():
    assert calc.faltantes_criticos(calc.perfil_demo()) == []
    p = calc.perfil_demo()
    p["edad_retiro"] = None
    assert calc.faltantes_criticos(p) == ["edad_retiro"]


def test_reporte_tiene_seis_secciones():
    reporte = sintesis.generar_reporte(calc.analizar(calc.perfil_demo()))
    valido, _ = sintesis.revisar_secciones(reporte)
    assert valido
    assert "la mejor opción" not in reporte.lower()
    assert len(reporte.split()) <= 600
