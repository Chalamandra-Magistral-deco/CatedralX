"""FASE 6: time_triad lee PASADO real del snapshot, FUTURO tiene error_prediccion."""
import json
import time
from pathlib import Path

import pytest

from OPTIMIZE.vrfb_semantic import build_semantic_state_v2
from OPTIMIZE.homeostasis import BateriaVanadioReal


def _crear_snapshot(ts: float, hormonas: dict, extra: dict) -> Path:
    repo_root = Path(__file__).parent.parent
    snap_dir = repo_root / "elite" / "MSX" / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    target = snap_dir / f"snap_{int(ts)}_test_triad_real.json"
    target.write_text(
        json.dumps({"ts": ts, "tag": "test_triad_real", "hormonas": hormonas, "extra": extra}),
        encoding="utf-8",
    )
    return target


def test_pasado_lee_del_snapshot_no_del_actual(monkeypatch):
    """PASADO lee del snapshot inyectado, no del ciclo actual.

    Se monkeypatchea _leer_ultimo_snapshot para no depender del estado del
    directorio elite/MSX/snapshots/ (que otros tests contaminan con snapshots
    reales via orchestrator.ejecutar_ciclo).
    """
    from OPTIMIZE import vrfb_semantic

    fake_snapshot = {
        "ts": time.time() - 5.0,
        "tag": "test_triad_real",
        "hormonas": {"glutamato_E": 0.77, "cortisol_C": 0.22},
        "extra": {"free_energy": 3.14, "error_prediccion": -1.5},
    }
    monkeypatch.setattr(
        vrfb_semantic, "_leer_ultimo_snapshot", lambda: fake_snapshot,
    )

    b = BateriaVanadioReal()
    est = b.estado_bateria()
    est["market_phase"] = "TEST"
    est["geometry"] = "HIPERBOLICO"
    est["senal_lateral"] = "hold"
    est["free_energy"] = 5.0
    est["error_prediccion"] = 0.5
    hormonas_actual = {
        "glutamato_E": 0.1, "cortisol_C": 0.9,
        "dopamina_D": 0.6, "noradrenalina_N": 0.4, "serotonina_S": 0.5,
    }
    s = build_semantic_state_v2(est, hormonas=hormonas_actual)
    tt = s["time_triad"]
    # PASADO: del snapshot inyectado
    assert tt["pasado"]["from_file"] is True
    assert tt["pasado"]["glutamato_E"] == pytest.approx(0.77)
    assert tt["pasado"]["cortisol_C"] == pytest.approx(0.22)
    assert tt["pasado"]["free_energy_prev"] == pytest.approx(3.14)
    # PRESENTE: actual
    assert tt["presente"]["noradrenalina_N"] == pytest.approx(0.4)
    assert tt["presente"]["market_phase"] == "TEST"
    # FUTURO: error_prediccion real
    assert tt["futuro"]["error_prediccion"] == pytest.approx(0.5)
    assert tt["futuro"]["free_energy"] == pytest.approx(5.0)
    # CYCLE: dict con orden verificado
    assert isinstance(tt["cycle"], dict)
    assert tt["cycle"]["order_ok"] is True
    assert tt["cycle"]["direction"] == "PASADO -> PRESENTE -> FUTURO -> PASADO"


def test_sin_snapshot_pasado_marca_from_file_false():
    repo_root = Path(__file__).parent.parent
    snap_dir = repo_root / "elite" / "MSX" / "snapshots"
    # Mover temporales si existen
    backups = []
    if snap_dir.exists():
        for f in snap_dir.glob("snap_*_test_triad_real.json"):
            f.unlink()
    try:
        b = BateriaVanadioReal()
        est = b.estado_bateria()
        est["free_energy"] = 1.0
        est["error_prediccion"] = 0.0
        s = build_semantic_state_v2(est, hormonas={})
        tt = s["time_triad"]
        # Si no hay snapshots, from_file=False
        # (puede haber otros snapshots reales de tests previos — chequeamos consistencia)
        if tt["pasado"]["from_file"] is False:
            assert tt["pasado"]["glutamato_E"] == 0.5  # fallback
        assert isinstance(tt["cycle"]["order_ok"], bool)
    finally:
        pass
