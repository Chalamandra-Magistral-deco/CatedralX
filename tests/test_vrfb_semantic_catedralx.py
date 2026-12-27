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
    # canon cell-centric: la arquitectura ya no reparte tanques por repo
    assert "arquitectura" in s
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


# --- v2: canon modo ≠ tanque ---
def test_semantic_v2_mode_idle_por_defecto():
    from OPTIMIZE.vrfb_semantic import build_semantic_state_v2
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    s = build_semantic_state_v2(b.estado_bateria())
    assert s["schema"] == "vrfb_semantic_v2"
    assert s["mode"] in ("IDLE", "DISCHARGE", "CHARGE", "FAULT")
    assert "gates" in s and "EXECUTE" in s["gates"]
    assert "electrochem" in s and "SOC_neg" in s["electrochem"]
    assert "power" in s and "P_neta_W" in s["power"]


def test_semantic_v2_descarga_activa_mode():
    from OPTIMIZE.vrfb_semantic import build_semantic_state_v2
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0, corriente_A=-1.0, dt_s=1.0)
    est = b.estado_bateria()
    s = build_semantic_state_v2(est)
    assert s["mode"] == "DISCHARGE"
    assert est["modo_electroquimico"] == "DISCHARGE"
    assert abs(est["delta_SOC"]) >= 0.0  # siempre presente


def test_h63_corriente_mueve_moles_y_persiste():
    """H63: I<0 debe mover moles y appendear evento si hay path."""
    import os
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    v2_0 = b.inventarios_mol["V2"]
    r = b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0,
                                corriente_A=-1.0, dt_s=1.0,
                                transaction_id="t-h63-1")
    assert r is not None
    assert b.inventarios_mol["V2"] < v2_0
    assert "previous_state_hash" in r and "new_state_hash" in r
    assert r["previous_state_hash"] != r["new_state_hash"]
    # Evento persistido si path existe (fallback a state_paths)
    p = BateriaVanadioReal._event_path()
    assert p.exists(), f"evento no persistido en {p}"


def test_h63_idle_no_mueve_moles():
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    v2_0 = b.inventarios_mol["V2"]
    r = b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0,
                                corriente_A=0.0, dt_s=1.0)
    assert r is not None
    assert b.inventarios_mol["V2"] == v2_0
