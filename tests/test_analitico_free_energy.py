"""
Casos analíticos exactos — free_energy.py
Valores calculados a mano contra la fórmula del docstring.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from elite.REASON.free_energy import free_energy, prediccion_interna

TOL = 1e-9


def test_fe_cero_total():
    """pred=0.5, gap=0, inercia=0, retorno=0, coherencia=1 → fe=0 EXACTO"""
    fe = free_energy(
        prediccion_tendencia=0.5,
        realidad_gap=0.0,
        inercia_observada=0.0,
        retorno_actual=0.0,
        coherencia_previa=1.0,
    )
    assert abs(fe) < TOL


def test_fe_solo_retorno():
    """retorno=0.1, todo lo demás neutro → fe = 1.0 * 1 * 2.5 = 2.5 EXACTO"""
    fe = free_energy(
        prediccion_tendencia=0.5,
        realidad_gap=0.0,
        inercia_observada=0.0,
        retorno_actual=0.1,
        coherencia_previa=1.0,
    )
    assert abs(fe - 2.5) < TOL


def test_fe_solo_gap():
    """gap=0.005, todo lo demás neutro → error_gap=1.0, fe=1.0*1*2.5=2.5 EXACTO"""
    fe = free_energy(
        prediccion_tendencia=0.5,
        realidad_gap=0.005,
        inercia_observada=0.0,
        retorno_actual=0.0,
        coherencia_previa=1.0,
    )
    assert abs(fe - 2.5) < TOL


def test_fe_decoherencia_duplica():
    """Con coherencia=0, factor=2 → fe=1*2*2.5=5.0 EXACTO"""
    fe = free_energy(
        prediccion_tendencia=0.5,
        realidad_gap=0.005,
        inercia_observada=0.0,
        retorno_actual=0.0,
        coherencia_previa=0.0,
    )
    assert abs(fe - 5.0) < TOL


def test_fe_saturado_a_20():
    """Inputs extremos → fe se satura en 20.0 EXACTO"""
    fe = free_energy(
        prediccion_tendencia=1.0,
        realidad_gap=10.0,
        inercia_observada=100.0,
        retorno_actual=100.0,
        coherencia_previa=0.0,
    )
    assert abs(fe - 20.0) < TOL


def test_prediccion_interna_hurst_neutro():
    """hurst=0.5, cross_ratio=0 → prob=0 EXACTO"""
    p = prediccion_interna(hurst=0.5, cross_ratio=0.0)
    assert abs(p) < TOL


def test_prediccion_interna_hurst_maximo():
    """hurst=1.0, cross_ratio=0 → fuerza=1.0, factor=1 → prob=1.0 EXACTO"""
    p = prediccion_interna(hurst=1.0, cross_ratio=0.0)
    assert abs(p - 1.0) < TOL


def test_prediccion_interna_ratio_maximo():
    """hurst=1.0, cross_ratio=5 → score=1.0, factor=0.5, prob=0.5 EXACTO"""
    p = prediccion_interna(hurst=1.0, cross_ratio=5.0)
    assert abs(p - 0.5) < TOL
