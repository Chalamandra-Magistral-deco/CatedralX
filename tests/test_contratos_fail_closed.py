import math

import pytest

from AEX.DECISION.operador import score_con_signo
from DSX.DEFENSE import defense

@pytest.mark.parametrize("fuerza", [-0.1, 1.1, math.nan, math.inf, -math.inf, True, "0.5", None])
def test_score_con_signo_rechaza_fuerza_invalida(fuerza):
    with pytest.raises(ValueError):
        score_con_signo("sell", fuerza)

def test_score_con_signo_conserva_direccion_y_cero():
    assert score_con_signo("buy", 0.5) == 0.5
    assert score_con_signo("sell", 0.5) == -0.5
    assert score_con_signo("hold", 0.5) == 0.0
    cero = score_con_signo("sell", 0.0)
    assert cero == 0.0 and math.copysign(1.0, cero) == 1.0

@pytest.mark.parametrize("estado", [
    {},
    {"entropia": None},
    {"entropia": math.nan},
    {"entropia": math.inf},
    {"entropia": -0.1},
    {"entropia": 1.1},
    {"entropia": True},
    {"entropia": "bad"},
])
def test_estado_defensivo_bloquea_sin_entropia_valida(monkeypatch, tmp_path, estado):
    monkeypatch.setattr(defense, "riesgo_ram_monitor", lambda: 0.2)
    monkeypatch.setattr(defense, "_panic_path", lambda: tmp_path / ".panic")
    resultado = defense.estado_defensivo(estado)
    assert resultado["bloqueo_activo"] is True
    assert resultado["riesgo_total"] == 1.0
    assert resultado["riesgo_codigo"] is None
    assert resultado["razon"] == "entropia_invalida"

def test_estado_defensivo_con_entropia_valida(monkeypatch, tmp_path):
    monkeypatch.setattr(defense, "_panic_path", lambda: tmp_path / ".panic")

    monkeypatch.setattr(defense, "riesgo_ram_monitor", lambda: 0.2)
    resultado = defense.estado_defensivo({"entropia": 0.8})
    assert resultado["riesgo_total"] == pytest.approx(0.47)
    assert resultado["bloqueo_activo"] is False
    assert resultado["razon"] is None

    monkeypatch.setattr(defense, "riesgo_ram_monitor", lambda: 1.0)
    resultado = defense.estado_defensivo({"entropia": 1.0})
    assert resultado["riesgo_total"] == pytest.approx(1.0)
    assert resultado["bloqueo_activo"] is True
