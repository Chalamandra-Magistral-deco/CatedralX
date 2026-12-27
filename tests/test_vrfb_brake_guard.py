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
