from OPTIMIZE.homeostasis import tamaño_posicion_optimo


def test_position_sizing_returns_zero_without_observations():
    assert tamaño_posicion_optimo([]) == 0.0


def test_position_sizing_allows_zero_exposure_for_negative_returns():
    assert tamaño_posicion_optimo([-0.02, -0.05, -0.01]) == 0.0


def test_position_sizing_can_select_positive_exposure_when_growth_improves():
    assert tamaño_posicion_optimo([0.04, 0.05, 0.03]) > 0.0

import pytest

from OPTIMIZE.homeostasis import _bounded, umbrales_seguridad

def test_bounded_usa_default_seguro_con_valores_invalidos():
    assert _bounded(None, "cortisol", 1.0) == 1.0
    assert _bounded(float("nan"), "dopamina", 0.0) == 0.0
    assert _bounded(float("inf"), "x", 0.25) == 0.25
    assert _bounded(True, "x", 0.25) == 0.25
    assert _bounded(10**400, "x", 0.25) == 0.25
    assert _bounded(2, "x", 0.25) == 1.0
    assert _bounded(-1, "x", 0.25) == 0.0
    with pytest.raises(ValueError):
        _bounded(0.5, "x", float("inf"))

def test_umbrales_seguridad_cae_a_defensivo_con_cortisol_invalido():
    result = umbrales_seguridad({"cortisol": None, "dopamina": float("nan")})
    assert result["modo_base"] == "DEFENSIVO"

