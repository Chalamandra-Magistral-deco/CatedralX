import pytest

from OPTIMIZE.homeostasis import BateriaVanadioReal
from OPTIMIZE.vrfb_tank_hal import MockVRFBTankHAL, TankCommand

def test_bateria_es_unico_llamador_y_posee_reloj():
    tiempos = iter([100.0, 100.0, 102.5])
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: next(tiempos))

    assert b.tanques["timestamp"] == 0.0
    assert b.tanques["contactor"] == "OFF"

    t = b.comandar_tanques(
        50, 25, ruta="OUTPUT", contactor="DISCHARGE"
    )
    assert t["timestamp"] == 0.0
    assert t["flow_anolito_mL_min"] == 60.0
    assert t["flow_catolito_mL_min"] == 30.0
    assert t["output_open"] is True
    assert t["perceive_open"] is False

    t = b.detener_tanques()
    assert t["timestamp"] == 2.5
    assert t["flow_effective_mL_min"] == 0.0
    assert t["contactor"] == "OFF"

def test_comando_invalido_no_muta_hal():
    hal = MockVRFBTankHAL()
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    antes = hal.read().to_dict()
    with pytest.raises(ValueError):
        b.comandar_tanques(50, 50, ruta="BAD")
    assert hal.read().to_dict() == antes

def test_sin_hal_no_se_finge_comando():
    b = BateriaVanadioReal()
    with pytest.raises(RuntimeError):
        b.comandar_tanques()

def test_estado_refresca_telemetria_sin_avanzar_reloj():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    hal.apply(TankCommand(
        5, 100, 100, perceive_open=True, contactor="CHARGE"
    ))
    estado = b.estado_bateria()
    assert estado["tanques"]["timestamp"] == 5.0
    assert estado["tanques"]["flow_effective_mL_min"] == 120.0
    assert estado["corazon"]["flujo_efectivo_mL_min"] == 120.0

def test_orchestrator_inyecta_hal_por_defecto():
    from REASON.orchestrator import Orchestrator

    orchestrator = Orchestrator()
    assert orchestrator.bateria_vrfb.tank_hal is not None
    estado = orchestrator.bateria_vrfb.estado_bateria()
    assert estado["tanques"] is not None
    assert estado["tanques"]["contactor"] == "OFF"
    assert estado["tanques"]["flow_effective_mL_min"] == 0.0
