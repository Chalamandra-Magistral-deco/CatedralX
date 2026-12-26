import pytest
from DSX.DEFENSE.defense import limitar_tasa
from MCX.OPTIMIZE import resico, reserve_estimator
from AEX.DECISION.posicion import decision_con_histeresis

def test_limite_de_tasa():
    t = []
    assert [limitar_tasa(t, 2, 10) for _ in range(3)] == [False, False, True]
    assert len(t) == 2

def test_reserva_unica():
    assert resico.estimar_reserva is reserve_estimator.estimar_reserva
    assert resico.estimar_reserva(1000)["reserva_estimada"] == 20.0

def test_resistencia():
    assert resico.resistencia(0.2, 0.4, 50)["resistencia"] == pytest.approx(0.8)
    assert resico.consolidacion(0.5, 5)["nuevo"] == pytest.approx(0.6)

@pytest.mark.parametrize("score,esperado",
    [(0.1, "buy"), (0.2, "hold"), (0.21, "buy"), (-0.21, "sell")])
def test_histeresis(score, esperado):
    assert decision_con_histeresis(score, "buy") == esperado
