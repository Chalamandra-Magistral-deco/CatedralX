import json

import pytest

from OPTIMIZE.homeostasis import BateriaVanadioReal
from OPTIMIZE.procesador import ProcesadorEndocrino
from bin.consume_venous import apply_venous

@pytest.fixture(autouse=True)
def hormonas_key(monkeypatch):
    monkeypatch.setenv("CATEDRALX_HORMONAS_HMAC_KEY", "x" * 40)
    monkeypatch.delenv("CATEDRALX_HORMONAS_KEYRING", raising=False)
    monkeypatch.delenv("CATEDRALX_HORMONAS_ACTIVE_KEY_ID", raising=False)

def signed_state(tmp_path):
    state = tmp_path / "hormonas.json"
    processor = ProcesadorEndocrino(output_path=state)
    processor.guardar()
    return state, processor

def write_venous(tmp_path, events):
    venous = tmp_path / "ledger.venous.jsonl"
    venous.write_text(
        "".join(json.dumps(event) + "\n" for event in events),
        encoding="utf-8",
    )
    return venous

def test_consumer_verifies_dedupes_allowlists_and_refirms(tmp_path):
    state, processor = signed_state(tmp_path)
    before = processor.conc["dopamina_D"]
    event = {
        "event_type": "feedback",
        "event_id": "evt-1",
        "payload": {
            "hormone_delta": {
                "dopamina_D": 0.1,
                "noradrenalina_N": 0.2,
                "clave_arbitraria": 1.0,
            }
        },
    }
    venous = write_venous(tmp_path, [event, event])

    assert apply_venous(venous, state_path=state) == 1
    concentrations = ProcesadorEndocrino(output_path=state).leer_estado_actual()[
        "concentracion_actual"
    ]
    assert concentrations["dopamina_D"] == pytest.approx(min(1.0, before + 0.1))
    assert concentrations["noradrenalina_N"] == pytest.approx(0.7)
    assert "clave_arbitraria" not in concentrations

    assert apply_venous(venous, state_path=state) == 0
    concentrations = ProcesadorEndocrino(output_path=state).leer_estado_actual()[
        "concentracion_actual"
    ]
    assert concentrations["dopamina_D"] == pytest.approx(min(1.0, before + 0.1))

def test_consumer_rejects_tampered_state(tmp_path):
    state, _processor = signed_state(tmp_path)
    data = json.loads(state.read_text(encoding="utf-8"))
    data["concentracion_actual"]["cortisol_C"] = 0.123
    state.write_text(json.dumps(data), encoding="utf-8")
    venous = write_venous(
        tmp_path,
        [
            {
                "event_type": "feedback",
                "event_id": "evt-tampered",
                "payload": {"hormone_delta": {"dopamina_D": 0.1}},
            }
        ],
    )

    with pytest.raises(PermissionError):
        apply_venous(venous, state_path=state)

def test_live_processor_reloads_verified_external_change(tmp_path):
    state, processor = signed_state(tmp_path)
    before = processor.conc["cortisol_C"]
    venous = write_venous(
        tmp_path,
        [
            {
                "event_type": "feedback",
                "event_id": "evt-reload",
                "payload": {"hormone_delta": {"cortisol": 0.1}},
            }
        ],
    )

    assert apply_venous(venous, state_path=state) == 1
    concentrations = processor.recargar_desde_disco()["concentracion_actual"]
    assert concentrations["cortisol_C"] == pytest.approx(min(1.0, before + 0.1))

def test_battery_architecture_owners_and_roles():
    state = BateriaVanadioReal().estado_bateria()
    assert state["arquitectura"]["tanque_catolito_propietario"] == "Agents"
    assert state["arquitectura"]["tanque_anolito_propietario"] == "OPTIMIZE"
    assert state["arquitectura"]["celda"] == "REASON"
    assert state["corazon"]["catolito_rol"].startswith("Agents:")
    assert state["corazon"]["anolito_rol"].startswith("OPTIMIZE:")


def test_leyes_caudal_y_poiseuille_son_inversas():
    from OPTIMIZE.leyes_biomimeticas import (
        caudal_maximo_poiseuille_mL_min,
        caudal_requerido_mL_min,
        corriente_maxima_por_caudal_A,
        delta_p_poiseuille_Pa,
    )

    caudal = caudal_requerido_mL_min(9.6485, 1.0, 0.5)
    assert caudal == pytest.approx(12.0)
    assert corriente_maxima_por_caudal_A(caudal, 1.0, 0.5) == pytest.approx(9.6485)

    caudal_poiseuille = caudal_maximo_poiseuille_mL_min(1000.0, 0.001, 0.001, 1.0)
    assert delta_p_poiseuille_Pa(
        caudal_poiseuille, 0.001, 0.001, 1.0
    ) == pytest.approx(1000.0)
