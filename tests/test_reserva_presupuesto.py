from types import SimpleNamespace

import pytest

import ENERGY.resource_governor as gov
from OPTIMIZE.homeostasis import BateriaVanadioReal
from OPTIMIZE.vrfb_semantic import build_semantic_state


@pytest.mark.parametrize("saldo, esperado", [
    (10000, True), (101, True), (100.5, False), (100, False),
])
def test_reserva_sigue_al_saldo(monkeypatch, saldo, esperado):
    for var in ("OPERATIONAL_RESERVE", "CYCLE_COST"):
        monkeypatch.delenv(f"CATEDRALX_ENERGY_{var}", raising=False)
    monkeypatch.setattr(
        gov, "energy_budget_snapshot",
        lambda: {"operational": SimpleNamespace(charge=saldo)})
    ok = gov.operational_reserve_ok()
    estado = BateriaVanadioReal().estado_bateria(reserva_externa=ok)
    assert ok is esperado
    assert estado["reserva_ok"] is esperado
    sintomas = build_semantic_state(estado)["symptoms"]
    assert ("agotamiento_reserva" in sintomas) is (not esperado)
    if not esperado:
        assert estado["energia_ok"] is False
