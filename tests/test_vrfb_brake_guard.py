from DSX.DEFENSE.guards import vrfb_brake_guard



def test_brake_engaged_blocks():
    g = vrfb_brake_guard({"brake_engaged": True, "symptoms": ["reposo_defensivo"]})
    assert g["blocked"] is True
    assert "vrfb_brake_engaged" in g["reasons"]


def test_symptoms_blocks_without_brake_flag():
    g = vrfb_brake_guard({"brake_engaged": False, "symptoms": ["desbalance_hidrico"]})
    assert g["blocked"] is True
    assert "vrfb_desbalance_hidrico" in g["reasons"]


def test_panic_blocks_even_without_state():
    g = vrfb_brake_guard(None, panic=True)
    assert g["blocked"] is True
    assert "panic_active" in g["reasons"]


def test_brake_guard_sin_semantica_bloquea():
    g = vrfb_brake_guard(None)
    assert g["blocked"] is True
    assert "vrfb_semantic_missing" in g["reasons"]

def test_brake_guard_sintomas_malformados_bloquea():
    g = vrfb_brake_guard({
        "brake_engaged": False,
        "symptoms": "desbalance_hidrico",
    })
    assert g["blocked"] is True
    assert "vrfb_symptoms_invalid" in g["reasons"]

def test_brake_guard_sintomas_semanticos_bloquean_sin_flag():
    for symptom in (
        "reposo_defensivo",
        "despolarizacion_umbral",
        "telemetria_invalida",
        "fuga_tanques",
        "cortocircuito_hidraulico",
        "sin_flujo",
    ):
        g = vrfb_brake_guard({"brake_engaged": False, "symptoms": [symptom]})
        assert g["blocked"] is True
        assert f"vrfb_{symptom}" in g["reasons"]


# --- v2: gates.EXECUTE ---
def test_v2_execute_false_blocks():
    g = vrfb_brake_guard({
        "schema": "vrfb_semantic_v2",
        "mode": "DISCHARGE",
        "brake_engaged": False,
        "gates": {"EXECUTE": False, "energia_ok": True},
        "symptoms": [],
    })
    assert g["blocked"] is True
    assert "vrfb_execute_false" in g["reasons"]


def test_v2_mode_fault_blocks():
    g = vrfb_brake_guard({
        "schema": "vrfb_semantic_v2",
        "mode": "FAULT",
        "brake_engaged": False,
        "gates": {"EXECUTE": True},
        "symptoms": [],
    })
    assert g["blocked"] is True
    assert "vrfb_mode_fault" in g["reasons"]


def test_v2_execute_true_allows():
    g = vrfb_brake_guard({
        "schema": "vrfb_semantic_v2",
        "mode": "DISCHARGE",
        "brake_engaged": False,
        "gates": {"EXECUTE": True},
        "symptoms": [],
    })
    assert g["blocked"] is False
    assert g["allowed"] is True

def test_vrfb_brake_guard_rechaza_payloads_malformados():
    malformados = [
        {},
        {"schema": "vrfb_semantic_v2", "gates": {}},
        {"schema": "vrfb_semantic_v2", "brake_engaged": False, "symptoms": []},
        {"gates": {"EXECUTE_battery": 0}},
        {"gates": {"EXECUTE_battery": "false"}},
        {"gates": {"EXECUTE": 0}},
        {"brake_engaged": 0, "symptoms": []},
        {"symptoms": [123]},
        {"mode": "fault"},
        {"gates": "invalid"},
    ]
    for payload in malformados:
        g = vrfb_brake_guard(payload)
        assert g["blocked"] is True, payload
        assert g["allowed"] is False, payload

    assert vrfb_brake_guard(
        {"brake_engaged": False, "symptoms": []}
    )["allowed"] is True
    assert vrfb_brake_guard({
        "schema": "vrfb_semantic_v2",
        "brake_engaged": False,
        "gates": {"EXECUTE_battery": True},
        "mode": "NORMAL",
        "symptoms": [],
    })["allowed"] is True

