import pytest

from OPTIMIZE.homeostasis import BateriaVanadioReal
from PERCEIVE.percepcion import construir_sensory_input, from_snapshot
from OPTIMIZE.procesador import ProcesadorEndocrino
from REASON.schemas import SensoryInput

def test_sensory_input_declares_bio_fields():
    sensory = SensoryInput(precio_historico=[100.0] * 30, precio_actual=100.0)
    assert sensory.trpv1_dolor == 0.0
    assert sensory.bdnf_plasticidad == 1.0
    assert sensory.plasticidad_bloqueada is False
    assert sensory.radar_alerta is None

def test_percepcion_populates_declared_bio_fields():
    prices = [100.0, 101.0] * 15
    sensory = construir_sensory_input(
        {"historial_precios": prices, "precio": prices[-1], "source": "test",
         "radar_alerta": {"detected": True}}
    )
    assert 0.0 < sensory.trpv1_dolor <= 1.0
    assert 0.0 <= sensory.bdnf_plasticidad < 1.0
    assert sensory.radar_alerta == {"detected": True}

def test_from_snapshot_rejects_gap_out_of_range():
    snapshot = {"PERCEIVE": {
        "historial_precios": [100.0] * 30, "precio": 100.0,
        "gap": 1.01, "inercia": 0.0, "source": "test",
    }}
    with pytest.raises(ValueError):
        from_snapshot(snapshot)

def test_leer_estado_actual_returns_isolated_copy(tmp_path):
    procesador = ProcesadorEndocrino(tmp_path / "hormonas.json")
    estado = procesador.leer_estado_actual()
    estado["concentracion_actual"]["cortisol_C"] = 0.99
    assert procesador.leer_estado_actual()["concentracion_actual"]["cortisol_C"] != 0.99

def test_vrfb_energy_gate_separates_orders_authorization():
    bateria = BateriaVanadioReal()
    bateria.inyectar_electrolitos(0.2159, 0.3916, 0.5, 0.01, 0.0)
    normal = bateria.estado_bateria()
    assert normal["seguridad_operativa_ok"] is True
    assert normal["energia_modelada"] is False
    assert normal["energia_disponible"] is None
    assert normal["energia_ok"] is True
    assert normal["ejecucion"] is False
    assert normal["authorization_ok"] is False
    assert normal["orders_allowed"] is False

    sin_reserva = bateria.estado_bateria(reserva_externa=False)
    assert sin_reserva["seguridad_operativa_ok"] is True
    assert sin_reserva["reserva_ok"] is False
    assert sin_reserva["energia_ok"] is False
    assert sin_reserva["ejecucion"] is False
    assert sin_reserva["authorization_ok"] is False
    assert sin_reserva["orders_allowed"] is False

    bateria.inyectar_electrolitos(0.2159, 0.8, 0.5, 0.01, 0.0)
    defensivo = bateria.estado_bateria()
    assert defensivo["seguridad_operativa_ok"] is False
    assert defensivo["energia_modelada"] is False
    assert defensivo["energia_disponible"] is None
    assert defensivo["energia_ok"] is False
    assert defensivo["ejecucion"] is False
    assert defensivo["authorization_ok"] is False
    assert defensivo["orders_allowed"] is False
