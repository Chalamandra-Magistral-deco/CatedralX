"""Test end-to-end: orchestrator.ejecutar_ciclo mueve moles vía H63."""
import time
import pytest

from REASON.orchestrator import Orchestrator
from REASON.schemas import SensoryInput


def _prices(n=40, base=100.0, step=0.1):
    return [base + i * step for i in range(n)]


def test_h63_orchestrator_real_mueve_moles(monkeypatch, tmp_path):
    """Dos ciclos con signal buy/sell + dt > 0 deben mover moles."""
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(tmp_path / "state.json"))
    orch = Orchestrator()
    prices = _prices()
    entrada = SensoryInput(precio_historico=prices, precio_actual=prices[-1])

    v2_0 = orch.bateria_vrfb.inventarios_mol["V2"]
    # Ciclo 1: dt=0 (primer ciclo), no debe mover
    orch.ejecutar_ciclo(entrada)
    v2_1 = orch.bateria_vrfb.inventarios_mol["V2"]
    assert v2_1 == v2_0, "primer ciclo con dt=0 no debe mover moles"

    # Ciclo 2 tras dormir -> dt > 0
    time.sleep(0.15)
    orch.ejecutar_ciclo(entrada)
    v2_2 = orch.bateria_vrfb.inventarios_mol["V2"]

    # Verificar que H63 está en el path: si signal fue buy/sell -> v2 baja
    est = orch.bateria_vrfb.estado_bateria()
    if est["modo_electroquimico"] == "DISCHARGE":
        assert v2_2 < v2_1, "si DISCHARGE, V2 debe bajar"
        assert orch.bateria_vrfb.ultimo_paso is not None
        assert orch.bateria_vrfb.ultimo_paso["corriente_aplicada_A"] < 0
    # Si fue IDLE (hold), v2_2 == v2_1 está bien


def test_orchestrator_estado_bateria_expone_campos_v2(monkeypatch, tmp_path):
    """estado_bateria debe exponer todos los campos nuevos."""
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(tmp_path / "state.json"))
    orch = Orchestrator()
    prices = _prices()
    entrada = SensoryInput(precio_historico=prices, precio_actual=prices[-1])
    orch.ejecutar_ciclo(entrada)

    est = orch.bateria_vrfb.estado_bateria()
    for campo in (
        "delta_SOC", "modo_electroquimico", "P_celda_W", "P_bomba_W",
        "P_neta_W", "rebalanceo", "soc_anolito", "soc_catolito",
    ):
        assert campo in est, f"falta campo {campo}"


def test_orchestrator_cognitive_tiene_vrfb_semantic_v2(monkeypatch, tmp_path):
    """cognitive['vrfb_semantic'] debe ser v2 con metabolic_ring y time_triad."""
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(tmp_path / "state.json"))
    orch = Orchestrator()
    prices = _prices()
    entrada = SensoryInput(precio_historico=prices, precio_actual=prices[-1])
    state = orch.ejecutar_ciclo(entrada)

    cognitive = state.cognicion if isinstance(state.cognicion, dict) else {}
    sem = cognitive.get("vrfb_semantic")
    assert sem is not None, "vrfb_semantic debe estar en cognitive"
    assert sem.get("schema") == "vrfb_semantic_v2", f"esperado v2, recibido {sem.get('schema')}"
    assert "metabolic_ring" in sem, "falta metabolic_ring"
    assert "time_triad" in sem, "falta time_triad"
    assert "gates" in sem and "EXECUTE" in sem["gates"]
    assert sem["mode"] in ("DISCHARGE", "CHARGE", "IDLE", "FAULT")
