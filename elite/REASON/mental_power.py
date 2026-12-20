"""Medidor de Carga Mental (Eje HPA).

Calcula la carga cognitiva combinando el estrés (cortisol) y la sorpresa
(free_energy). Este valor es el que se muestra en el blueprint como
"Carga Mental" dentro del Modo Protección.
"""


def evaluate_stress(cortisol: float, free_energy: float) -> float:
    """Combine endocrine stress and surprise into a value in ``[0, 1]``."""
    cortisol_load = max(0.0, min(1.0, float(cortisol)))
    energy_load = max(0.0, min(1.0, float(free_energy) / 20.0))
    return round(cortisol_load * 0.6 + energy_load * 0.4, 4)
