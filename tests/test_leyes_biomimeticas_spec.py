"""Paridad con spec v3.0: Hill, BDNF, Poiseuille, Nernst, GHK."""
import math
import pytest

from PERCEIVE.sensors import trpv1, calcular_bdnf
from PERCEIVE.api_pulse import caudal_poiseuille


# ---------- TRPV1 / Hill ----------

def test_trpv1_hill_exacto():
    assert trpv1(0.0) == 0.0
    assert trpv1(100.0) > 0.999
    assert trpv1(100.0) <= 1.0
    assert trpv1(0.1) < trpv1(0.5) < trpv1(0.9)


def test_trpv1_media_saturacion_en_kd():
    # Hill S^n/(Kd+S^n) satura al 50% en S = Kd^(1/n)
    S_medio = 0.35 ** (1.0 / 3.0)
    assert math.isclose(trpv1(S_medio), 0.5, rel_tol=1e-6)


def test_trpv1_media_saturacion_con_n1():
    # Con n=1 la media saturación está exactamente en S=Kd
    assert math.isclose(trpv1(0.35, n=1.0), 0.5, rel_tol=1e-6)


# ---------- BDNF ----------

def test_bdnf_plasticidad_alta():
    r = calcular_bdnf(0.1)
    assert r["plasticidad"] == pytest.approx(0.9)
    assert r["plasticidad_bloqueada"] is False
    assert r["asimilacion_permitida"] is True


def test_bdnf_plasticidad_bloqueada():
    r = calcular_bdnf(0.9)
    assert r["plasticidad"] == pytest.approx(0.1)
    assert r["plasticidad_bloqueada"] is True
    assert r["asimilacion_permitida"] is False


def test_bdnf_umbral_borde_estricto():
    # plasticidad = 1 - t. Umbral = 0.30 estricto.
    r_ok   = calcular_bdnf(0.69)   # plasticidad 0.31 → no bloqueada
    r_borde = calcular_bdnf(0.70)  # plasticidad ~0.30 → borde, NO bloqueada
    r_bloq = calcular_bdnf(0.71)   # plasticidad 0.29 → bloqueada
    assert r_ok["plasticidad_bloqueada"] is False
    assert r_borde["plasticidad"] == pytest.approx(0.3, abs=1e-9)
    assert r_borde["plasticidad_bloqueada"] is False
    assert r_bloq["plasticidad_bloqueada"] is True


# ---------- Poiseuille ----------

def test_poiseuille_spec_basico():
    r = caudal_poiseuille(latencia_red_ms=50.0, cola_tareas=20.0)
    assert r["presion_red"] == 50.0
    assert r["radio_banda"] == 80.0
    Q_esperado = math.pi * (80.0 ** 4) * 50.0 / (8 * 0.003 * 0.1)
    assert math.isclose(r["caudal"], Q_esperado, rel_tol=1e-9)


def test_poiseuille_presion_minima():
    r = caudal_poiseuille(latencia_red_ms=0.1, cola_tareas=0.0)
    assert r["presion_red"] == 1.0


def test_poiseuille_cola_saturada():
    r = caudal_poiseuille(latencia_red_ms=100.0, cola_tareas=100.0)
    assert r["radio_banda"] == 0.1
    assert r["saturacion_canal"] is True


def test_poiseuille_escala_r4():
    r1 = caudal_poiseuille(latencia_red_ms=10.0, cola_tareas=50.0)  # r=50
    r2 = caudal_poiseuille(latencia_red_ms=10.0, cola_tareas=0.0)   # r=100
    assert math.isclose(r2["caudal"] / r1["caudal"], 16.0, rel_tol=1e-9)


# ---------- Paridad Nernst / GHK ----------

def test_paridad_nernst_homeostasis():
    from OPTIMIZE.homeostasis import calcular_nernst
    E = calcular_nernst(1.0, 1.0)
    assert 1.20 < E < 1.30


def test_ghk_reposo_fisiologico():
    from OPTIMIZE.homeostasis import estado_homeostatico
    res = estado_homeostatico(
        {"dopamina_D": 0.5, "cortisol_C": 0.3, "serotonina_S": 0.5},
        {"volatilidad": 0.0, "gap": 0.0},
    )
    ghk_mv = res.get("ghk_membrana_mV")
    assert ghk_mv is not None
    assert -90.0 < ghk_mv < -50.0
