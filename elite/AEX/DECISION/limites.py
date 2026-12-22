"""Límites Homeostáticos (Membrana Celular).

Define los límites máximos de exposición (tamaño de posición). El tamaño final
es el mínimo de todos los recursos disponibles (Kelly, DSX, Energía Libre).
Evita que la célula (el capital) se sobreexponga y estalle ante una
perturbación externa.
"""
import math


def calcular_tamano_final(
    tamano_kelly: float,
    tamano_optimizado: float,
    limite_defensa: float,
    energia_libre: float,
    limite_exposicion: float = 0.1,
) -> float:
    """Return the most restrictive position size after all risk limits."""
    for nombre, v in (
        ("tamano_kelly", tamano_kelly), ("tamano_optimizado", tamano_optimizado),
        ("limite_defensa", limite_defensa), ("energia_libre", energia_libre),
        ("limite_exposicion", limite_exposicion),
    ):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise ValueError(f"{nombre} debe ser numérico, finito y no negativo.")
    factor_fe = max(0.1, 1.0 - (energia_libre / 20.0))
    tamano_fe = tamano_kelly * factor_fe
    return min(
        tamano_kelly,
        tamano_optimizado,
        limite_defensa,
        tamano_fe,
        limite_exposicion,
    )


def limite_por_riesgo(riesgo_total: float) -> float:
    """Return the allowed position size for the compound risk level."""
    if riesgo_total > 0.9:
        return 0.0
    if riesgo_total > 0.7:
        return 0.02
    return 0.1
