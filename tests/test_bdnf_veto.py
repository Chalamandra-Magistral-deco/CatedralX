"""Integración: plasticidad_bloqueada=True → hold forzado."""
import pytest

from REASON.orchestrator import Orchestrator
from REASON.schemas import SensoryInput


def _prices(n=40, base=100.0, step=0.1):
    return [base + i * step for i in range(n)]


def test_bdnf_veto_fuerza_hold(monkeypatch, tmp_path):
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(tmp_path / "state.json"))
    orch = Orchestrator()
    prices = _prices()
    entrada = SensoryInput(
        precio_historico=prices,
        precio_actual=prices[-1],
        trpv1_dolor=0.9,
        bdnf_plasticidad=0.1,
        plasticidad_bloqueada=True,
    )
    state = orch.ejecutar_ciclo(entrada)
    assert state.decision == "hold"
    assert state.regimen == "BDNF_PLASTICIDAD_HOLD"
    assert state.señal_combinada == "lateral"


def test_bdnf_sin_bloqueo_no_fuerza_hold(monkeypatch, tmp_path):
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(tmp_path / "state.json"))
    orch = Orchestrator()
    prices = _prices()
    entrada = SensoryInput(
        precio_historico=prices,
        precio_actual=prices[-1],
        trpv1_dolor=0.1,
        bdnf_plasticidad=0.9,
        plasticidad_bloqueada=False,
    )
    state = orch.ejecutar_ciclo(entrada)
    assert state.regimen != "BDNF_PLASTICIDAD_HOLD"
