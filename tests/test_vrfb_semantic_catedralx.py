import pytest
from OPTIMIZE.vrfb_semantic import build_semantic_state, SCHEMA_VERSION, SIDE
from OPTIMIZE.homeostasis import BateriaVanadioReal
from OPTIMIZE.vrfb_tank_hal import MockVRFBTankHAL


def test_semantic_catedralx_normal():
    b = BateriaVanadioReal(tank_hal=MockVRFBTankHAL())
    b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0)
    s = build_semantic_state(b.estado_bateria())
    assert s["schema"] == SCHEMA_VERSION
    assert s["side"] == SIDE
    assert isinstance(s["potential_V"], float)
    assert isinstance(s["brake_engaged"], bool)
    assert "symptoms" in s


def test_semantic_catedralx_defensivo_activa_brake():
    b = BateriaVanadioReal()
    b.inyectar_electrolitos(0.1, 0.9, 0.1, 0.01, 0.0)
    s = build_semantic_state(b.estado_bateria())
    assert s["brake_engaged"] is True
