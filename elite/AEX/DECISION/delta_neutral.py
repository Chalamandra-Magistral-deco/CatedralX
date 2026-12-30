"""Mecanismo de Defensa (Homeostasis Direccional).

Calcula el delta neto de una posición y recomienda coberturas (hedges)
para neutralizarlo. Es el equivalente biológico a mantener el equilibrio
físico ante un empujón externo, evitando caídas por movimientos bruscos.
"""

import math
import time
from typing import Any


def _finite_observed(
    name: str,
    value: Any,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    exclusive_minimum: bool = False,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} debe ser un número observado finito")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} debe ser un número observado finito")
    if minimum is not None:
        if exclusive_minimum and number <= minimum:
            raise ValueError(f"{name} está fuera de rango")
        if not exclusive_minimum and number < minimum:
            raise ValueError(f"{name} está fuera de rango")
    if maximum is not None and number > maximum:
        raise ValueError(f"{name} está fuera de rango")
    return number


class DeltaNeutral:
    """Estimate and offset net delta for a spot position."""

    def __init__(self) -> None:
        self.posicion_neta = 0.0
        self.delta_total = 0.0
        self.gamma_total = 0.0
        self.hedge_ratio = 0.0
        self.ultimo_ajuste = 0

    def calcular_delta(self, precio: float, hurst: float, volatilidad: float) -> float:
        """Return an approximate delta based on the market regime."""
        precio_obs = _finite_observed("precio", precio, minimum=0.0, exclusive_minimum=True)
        hurst_obs = _finite_observed("hurst", hurst, minimum=0.0, maximum=1.0)
        volatilidad_obs = _finite_observed("volatilidad", volatilidad, minimum=0.0)
        if hurst_obs > 0.65:
            return 0.85 if precio_obs > 75000 else -0.85
        if hurst_obs < 0.45:
            return 0.35
        return 0.15 * (1.0 - abs(volatilidad_obs * 100.0))

    def ajustar_hedge(
        self,
        posicion_spot: float,
        hurst: float,
        volatilidad: float,
        precio: float,
    ) -> dict[str, Any]:
        """Calculate and store the hedge required to offset spot delta."""
        posicion_obs = _finite_observed("posicion_spot", posicion_spot)
        precio_obs = _finite_observed("precio", precio, minimum=0.0, exclusive_minimum=True)
        hurst_obs = _finite_observed("hurst", hurst, minimum=0.0, maximum=1.0)
        volatilidad_obs = _finite_observed("volatilidad", volatilidad, minimum=0.0)
        delta = self.calcular_delta(precio_obs, hurst_obs, volatilidad_obs)
        self.posicion_neta = posicion_obs
        self.delta_total = delta * self.posicion_neta
        self.hedge_ratio = -self.delta_total
        self.ultimo_ajuste = int(time.time())

        return {
            "posicion_actual": round(self.posicion_neta, 6),
            "delta_neto": round(self.delta_total, 4),
            "hedge_recomendado": round(self.hedge_ratio, 6),
            "accion": "REDUCIR" if abs(self.delta_total) > 0.15 else "MANTENER",
            "regimen": (
                "TENDENCIA" if hurst_obs > 0.65
                else "REVERSIVA" if hurst_obs < 0.45
                else "LATERAL"
            ),
            "timestamp": self.ultimo_ajuste,
        }

    def estado(self) -> dict[str, Any]:
        """Return the current hedge state."""
        return {
            "delta_total": round(self.delta_total, 4),
            "hedge_ratio": round(self.hedge_ratio, 4),
            "exposicion_neta": round(abs(self.posicion_neta), 6),
            "neutral": abs(self.delta_total) < 0.08,
        }
