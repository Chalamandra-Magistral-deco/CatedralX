import math

import pytest

from AEX.DECISION.operador import ensamblar_operacion, score_con_signo
from REASON.financial_engine import analyze_financial_market


@pytest.mark.parametrize("k, senal, esperado", [
    (-0.001, "sell", "SELL"),
    (-0.01, "sell", "SELL"),
    (0.001, "buy", "BUY"),
])
def test_la_direccion_se_conserva(k, senal, esperado):
    r = analyze_financial_market(
        [100.0 * math.exp(k * i) for i in range(60)])
    assert r["signal"] == senal
    score = score_con_signo(r["signal"], r["signal_strength"])
    out = ensamblar_operacion(
        score, r["signal_strength"], r["regime"],
        0.1, 0.1, 0.1, 1.0, 0.5, 0.1)
    assert out["decision"] == esperado
