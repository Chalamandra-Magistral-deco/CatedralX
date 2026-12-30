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


def test_corriente_positiva_carga_por_perceive():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    paso = b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0,
        corriente_A=9.6485, dt_s=1.0,
    )
    assert b.tanques["perceive_open"] is True
    assert b.tanques["output_open"] is False
    assert b.tanques["contactor"] == "CHARGE"
    assert b.tanques["pump_pwm_anolito"] == pytest.approx(10.0)
    assert b.tanques["pump_pwm_catolito"] == pytest.approx(10.0)
    assert paso["flujo_anolito_mL_min"] == pytest.approx(12.0)
    assert paso["flujo_catolito_mL_min"] == pytest.approx(12.0)
    assert paso["corriente_aplicada_A"] == pytest.approx(9.6485)

def test_corriente_negativa_descarga_por_output_y_cero_apaga():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    paso = b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0,
        corriente_A=-9.6485, dt_s=1.0,
    )
    assert b.tanques["perceive_open"] is False
    assert b.tanques["output_open"] is True
    assert b.tanques["contactor"] == "DISCHARGE"
    assert paso["corriente_aplicada_A"] == pytest.approx(-9.6485)

    b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0,
        corriente_A=0.0, dt_s=1.0,
    )
    assert b.tanques["contactor"] == "OFF"
    assert b.tanques["flow_effective_mL_min"] == 0.0

def test_flujo_explicito_satura_pwm_y_paso_usa_flujo_real():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    paso = b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0,
        corriente_A=-1.0, dt_s=1.0,
        flujo_anolito_mL_min=240.0,
        flujo_catolito_mL_min=240.0,
    )
    assert b.tanques["pump_pwm_anolito"] == 100.0
    assert b.tanques["pump_pwm_catolito"] == 100.0
    assert paso["flujo_anolito_mL_min"] == 120.0
    assert paso["flujo_catolito_mL_min"] == 120.0

def test_utilizacion_invalida_no_comanda_hal():
    hal = MockVRFBTankHAL()
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    antes = hal.read().to_dict()
    with pytest.raises(ValueError):
        b.inyectar_electrolitos(
            0.5, 0.3, 0.5, 0.01, 0.0,
            corriente_A=1.0, dt_s=1.0,
            utilizacion_max_flujo=0.0,
        )
    assert hal.read().to_dict() == antes
    assert b.ciclos == 0

def test_excepcion_desde_charge_aisla_y_permite_recuperar():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0, corriente_A=1.0, dt_s=1.0,
    )
    assert b.tanques["contactor"] == "CHARGE"
    with pytest.raises(ValueError):
        b.inyectar_electrolitos(
            0.5, 0.3, 0.5, 0.01, 0.0,
            corriente_A=1.0, dt_s=1.0, utilizacion_max_flujo=0.0,
        )
    assert b.tanques["contactor"] == "OFF"
    assert b.tanques["flow_effective_mL_min"] == 0.0
    assert b.tanques["perceive_open"] is False
    assert b.tanques["output_open"] is False
    assert b.tanques["pump_pwm_anolito"] == 0.0
    assert b.tanques["pump_pwm_catolito"] == 0.0
    assert b.ciclos == 1
    b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0, corriente_A=1.0, dt_s=1.0,
    )
    assert b.tanques["contactor"] == "CHARGE"
    assert b.ciclos == 2

def test_corriente_nan_desde_charge_aisla():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0, corriente_A=1.0, dt_s=1.0,
    )
    with pytest.raises(ValueError):
        b.inyectar_electrolitos(
            0.5, 0.3, 0.5, 0.01, 0.0,
            corriente_A=float("nan"), dt_s=1.0,
        )
    assert b.tanques["contactor"] == "OFF"
    assert b.tanques["flow_effective_mL_min"] == 0.0
    assert b.ciclos == 1

def test_replay_transaction_no_recomanda_ni_incrementa():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    b = BateriaVanadioReal(tank_hal=hal, reloj=lambda: 10.0)
    paso = b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0,
        corriente_A=1.0, dt_s=1.0, transaction_id="tx-1",
    )
    antes = hal.read().to_dict()
    replay = b.inyectar_electrolitos(
        0.5, 0.3, 0.5, 0.01, 0.0,
        corriente_A=1.0, dt_s=1.0, transaction_id="tx-1",
    )
    assert replay["duplicada"] is True
    assert replay["corriente_aplicada_A"] == paso["corriente_aplicada_A"]
    assert hal.read().to_dict() == antes
    assert b.tanques["contactor"] == "CHARGE"
    assert b.ciclos == 1
    with pytest.raises(ValueError):
        b.inyectar_electrolitos(
            0.5, 0.3, 0.5, 0.01, 0.0,
            corriente_A=2.0, dt_s=1.0, transaction_id="tx-1",
        )
    assert b.tanques["contactor"] == "OFF"
    assert b.ciclos == 1
