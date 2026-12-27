from REASON.orchestrator import Orchestrator
from OPTIMIZE.vrfb_tank_hal import MockVRFBTankHAL


def test_h63_inyectar_con_corriente_mueve_moles():
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    v2_antes = b.inventarios_mol["V2"]
    v3_antes = b.inventarios_mol["V3"]
    # Descarga de 1 A durante 1 s
    r = b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0,
                                corriente_A=-1.0, dt_s=1.0)
    assert r is not None
    assert b.inventarios_mol["V2"] < v2_antes
    assert b.inventarios_mol["V3"] > v3_antes
    assert r["corriente_aplicada_A"] < 0.0
    assert r["duplicada"] is False


def test_h63_idle_no_mueve_moles():
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    v2_antes = b.inventarios_mol["V2"]
    # dt>0 con corriente 0 → ejecuta paso pero sin cambio
    r = b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0,
                                corriente_A=0.0, dt_s=1.0)
    assert r is not None
    assert b.inventarios_mol["V2"] == v2_antes
    assert r["corriente_aplicada_A"] == 0.0


def test_h63_sin_corriente_no_ejecuta_paso():
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    # Llamada legacy: sin corriente_A, dt_s=0 → no ejecuta paso
    r = b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0)
    assert r is None
    assert b.ultimo_paso is None


def test_h63_dos_ciclos_con_dt_mueven_moles_consecutivamente():
    from OPTIMIZE.homeostasis import BateriaVanadioReal
    b = BateriaVanadioReal()
    v2_0 = b.inventarios_mol["V2"]
    b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0,
                            corriente_A=-1.0, dt_s=1.0)
    v2_1 = b.inventarios_mol["V2"]
    b.inyectar_electrolitos(0.5, 0.3, 0.5, 0.01, 0.0,
                            corriente_A=-1.0, dt_s=1.0)
    v2_2 = b.inventarios_mol["V2"]
    assert v2_1 < v2_0
    assert v2_2 < v2_1
