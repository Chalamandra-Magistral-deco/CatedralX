import math
import pytest
from OPTIMIZE.vrfb_tank_hal import MockVRFBTankHAL, TankCommand

@pytest.mark.parametrize("cmd", [
    TankCommand(-1, 0, 0),
    TankCommand(0, math.nan, 0),
    TankCommand(0, 0, 101),
    TankCommand(0, 0, 0, perceive_open=1),
    TankCommand(0, 0, 0, contactor="BAD"),
    TankCommand(0, 0, 0, perceive_open=True, output_open=True),
])
def test_comando_invalido_no_muta(cmd):
    hal = MockVRFBTankHAL()
    with pytest.raises(ValueError):
        hal.apply(cmd)
    t = hal.read()
    assert t.timestamp == 0.0
    assert t.flow_effective_mL_min == 0.0

def test_ruta_salida_tambien_circula_y_cerrada_no():
    hal = MockVRFBTankHAL(q_max_mL_min=120)
    hal.apply(TankCommand(0, 50, 25, output_open=True, contactor="DISCHARGE"))
    t = hal.read()
    assert t.flow_anolito_mL_min == 60.0
    assert t.flow_catolito_mL_min == 30.0
    assert t.q_max_bomba_mL_min == 120.0
    hal.apply(TankCommand(1, 50, 25))
    assert hal.read().flow_effective_mL_min == 0.0

def test_dinamica_avanza_reloj_bomba_fuga_y_temperatura():
    hal = MockVRFBTankHAL(q_max_mL_min=120, tau_bomba_s=10,
                          tau_termica_s=10, fuga_mL_min=60)
    hal.apply(TankCommand(0, 100, 100, perceive_open=True, contactor="CHARGE"))
    assert hal.read().flow_effective_mL_min == 0.0
    hal.apply(TankCommand(10, 100, 100, perceive_open=True, contactor="CHARGE"))
    t = hal.read()
    esperado = 120 * (1 - math.exp(-1))
    assert t.timestamp == 10.0
    assert t.flow_effective_mL_min == pytest.approx(esperado)
    assert t.level_anolito_mL == pytest.approx(490.0)
    assert t.level_catolito_mL == pytest.approx(490.0)
    assert t.temp_anolito_C == pytest.approx(25 + 5 * (1 - math.exp(-1)))
    assert t.delta_p_kPa == pytest.approx(20 * esperado / 120)
    assert t.leak is True
    with pytest.raises(ValueError):
        hal.apply(TankCommand(9, 0, 0))
    assert hal.read().timestamp == 10.0

def test_emergency_stop_aisla_en_timestamp_actual():
    hal = MockVRFBTankHAL()
    hal.apply(TankCommand(5, 100, 100, perceive_open=True, contactor="CHARGE"))
    hal.emergency_stop()
    t = hal.read()
    assert t.timestamp == 5.0
    assert t.flow_effective_mL_min == 0.0
    assert t.perceive_open is False
    assert t.output_open is False
    assert t.contactor == "OFF"

@pytest.mark.parametrize("kwargs", [
    {"volume_mL": 0},
    {"q_max_mL_min": math.nan},
    {"nivel_inicial_mL": 1001},
    {"tau_bomba_s": -1},
    {"fuga_mL_min": -1},
])
def test_constructor_rechaza_calibracion_invalida(kwargs):
    with pytest.raises(ValueError):
        MockVRFBTankHAL(**kwargs)
