"""Invariante: los PARAMS baseline recuperan de saturación en ciclos calmos.

Protege contra calibraciones mal hechas: si alguien cambia un PARAM
(prod_D, alpha1, decay_A, ...) de forma que el sistema quede atrapado
en saturación de adrenalina sin recuperación, este test lo frena.
"""

import pytest

from OPTIMIZE.procesador import ProcesadorEndocrino


def test_baseline_params_recover_from_saturation():
    """Desde A=0.96 (saturación real observada en ciclos de mercado),
    25 ciclos calmos (inputs=0) deben devolver adrenalina < 0.8
    y dopamina/serotonina > 0.2."""
    proc = ProcesadorEndocrino()
    proc.conc = {
        "oxitocina_O": 0.34,
        "dopamina_D": 0.0,
        "serotonina_S": 0.0,
        "cortisol_C": 0.42,
        "adrenalina_A": 0.96,
        "melatonina_M": 0.20,
    }

    # Verifica trayectoria: crossover de adrenalina y recuperación D/S
    adrenalina_crossed = False
    for ciclo in range(25):
        proc.actualizar({"sorpresa": 0.0, "gap": 0.0, "inercia": 0.0})
        if proc.conc["adrenalina_A"] < 0.8:
            adrenalina_crossed = True

    assert adrenalina_crossed, (
        f"Adrenalina no cruzó 0.8 en 25 ciclos. "
        f"A={proc.conc['adrenalina_A']:.4f}, C={proc.conc['cortisol_C']:.4f}"
    )
    assert proc.conc["adrenalina_A"] < 0.8, (
        f"Adrenalina final {proc.conc['adrenalina_A']:.4f} >= 0.8"
    )
    assert proc.conc["dopamina_D"] > 0.2, (
        f"Dopamina final {proc.conc['dopamina_D']:.4f} <= 0.2"
    )
    assert proc.conc["serotonina_S"] > 0.2, (
        f"Serotonina final {proc.conc['serotonina_S']:.4f} <= 0.2"
    )


def test_recovery_is_monotonic_after_crossover():
    """Una vez que adrenalina cruza 0.8, no debe volver a subir
    con inputs calmos (no hay oscilación patológica)."""
    proc = ProcesadorEndocrino()
    proc.conc = {
        "oxitocina_O": 0.34,
        "dopamina_D": 0.0,
        "serotonina_S": 0.0,
        "cortisol_C": 0.42,
        "adrenalina_A": 0.96,
        "melatonina_M": 0.20,
    }

    cruzo = False
    prev_a = proc.conc["adrenalina_A"]
    for ciclo in range(25):
        proc.actualizar({"sorpresa": 0.0, "gap": 0.0, "inercia": 0.0})
        cur_a = proc.conc["adrenalina_A"]
        if cur_a < 0.8:
            cruzo = True
        if cruzo:
            assert cur_a <= prev_a + 1e-9, (
                f"Adrenalina subió tras crossover: "
                f"ciclo {ciclo}, {prev_a:.4f} -> {cur_a:.4f}"
            )
        prev_a = cur_a

    assert cruzo, "Nunca cruzó 0.8"
