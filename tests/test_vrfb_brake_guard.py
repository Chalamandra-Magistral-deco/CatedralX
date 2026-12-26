from DSX.DEFENSE.guards import vrfb_brake_guard


def test_no_state_no_block():
    g = vrfb_brake_guard(None)
    assert g["blocked"] is False
    assert g["allowed"] is True
    assert g["reasons"] == []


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
