import pytest
from OPTIMIZE.vrfb_semantic import build_semantic_state
from OPTIMIZE.homeostasis import BateriaVanadioReal
from OPTIMIZE.vrfb_tank_hal import MockVRFBTankHAL


def test_semantic_catedralx_normal():
    b = BateriaVanadioReal(tank_hal=MockVRFBTankHAL())
    b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0)
    s = build_semantic_state(b.estado_bateria())
    assert s["schema"] == "vrfb_semantic_v2"
    assert s["side"] == "anolito_retorno"
    assert s["propietario"] == "OPTIMIZE"
    assert s["celda"] == "REASON"
    assert s["origen_catolito"] == "Agents/task_contracts.py"
    assert s["arquitectura"]["tanque_catolito_propietario"] == "Agents"
    assert s["arquitectura"]["tanque_anolito_propietario"] == "OPTIMIZE"
    assert "anolito_reducido_V2" in s
    assert "anolito_oxidado_V3" in s
    assert "reserve_reduced_V4" not in s
    assert "oxidized_V5" not in s
    assert isinstance(s["potential_V"], float)
    assert isinstance(s["brake_engaged"], bool)
    assert "symptoms" in s


def test_semantic_catedralx_defensivo_activa_brake():
    b = BateriaVanadioReal()
    b.inyectar_electrolitos(0.1, 0.9, 0.1, 0.01, 0.0)
    s = build_semantic_state(b.estado_bateria())
    assert s["brake_engaged"] is True


def test_semantic_malformado_frena_sin_explotar():
    s = build_semantic_state({
        "potencial_celda": "mal",
        "energia_ok": True,
        "reserva_ok": True,
        "tanques": {"water_balance_drift_mL": float("nan")},
        "iones_mM": [],
    })
    assert s["side"] == "anolito_retorno"
    assert s["brake_engaged"] is True
    assert "telemetria_invalida" in s["symptoms"]
    assert s["flow_effective_mL_min"] is None


def test_semantic_fuga_corto_y_sin_flujo_frenan():
    s = build_semantic_state({
        "energia_ok": True,
        "reserva_ok": True,
        "modo": "ACTIVO",
        "tanques": {
            "leak": True,
            "perceive_open": True,
            "output_open": True,
            "contactor": "DISCHARGE",
            "flow_effective_mL_min": 0.0,
            "water_balance_drift_mL": 0.0,
        },
    })
    assert {
        "fuga_tanques",
        "cortocircuito_hidraulico",
        "sin_flujo",
    } <= set(s["symptoms"])
    assert s["brake_engaged"] is True
    assert s["contactor"] == "DISCHARGE"


def test_semantic_solo_iones_malformados_frena():
    s = build_semantic_state({
        "energia_ok": True,
        "reserva_ok": True,
        "modo": "ACTIVO",
        "iones_mM": [],
    })
    assert "telemetria_invalida" in s["symptoms"]
    assert s["brake_engaged"] is True
