"""Corazón Biomimético — facade sobre OPTIMIZE.

OPTIMIZE = corazón:
  - BateriaVanadioReal  : potencial_celda (Nernst), anolito V2+/V3+, catolito V4+/V5+
  - vrfb_semantic       : brake_engaged + symptoms (GABA sobre VRFB)
  - leyes_biomimeticas  : Poiseuille para caudal + throttle por saturación

Un latido = inyectar hormonas → leer estado → calcular Poiseuille → emitir dictamen.
"""
from __future__ import annotations
from typing import Any

from OPTIMIZE.homeostasis import BateriaVanadioReal
from OPTIMIZE.vrfb_semantic import build_semantic_state_v2
from OPTIMIZE.leyes_biomimeticas import bomba_corazon


class CorazonBiomimetico:
    """Corazón dual VRFB con latido y throttling por saturación."""

    def __init__(self, tank_hal=None, *,
                 r_base: float = 0.01, mu: float = 0.003,
                 L: float = 0.1, dp_max: float = 1.0):
        self.bateria = BateriaVanadioReal(tank_hal=tank_hal)
        self.r_base = r_base
        self.mu = mu
        self.L = L
        self.dp_max = dp_max

    def inyectar(self, *, dopamina: float, cortisol: float, serotonina: float,
                 volatilidad: float, gap: float, saturacion: float = 0.0) -> dict[str, Any]:
        self.bateria.inyectar_electrolitos(dopamina, cortisol, serotonina, volatilidad, gap)
        return self.latido(saturacion=saturacion)

    def latido(self, saturacion: float = 0.0) -> dict[str, Any]:
        estado = self.bateria.estado_bateria()
        semantic = build_semantic_state_v2(estado, hormonas=None)
        poiseuille = bomba_corazon(
            demanda=1.0 - saturacion,
            saturacion=saturacion,
            r_base=self.r_base, mu=self.mu, L=self.L, dp_max=self.dp_max,
        )
        return {
            "estado": estado,
            "semantic": semantic,
            "potencial_celda": estado.get("potencial_celda"),
            "poiseuille": poiseuille,
            "throttle_factor": poiseuille["throttle_factor"],
            "throttled": poiseuille["throttled"],
            "brake_engaged": semantic.get("brake_engaged"),
            "symptoms": semantic.get("symptoms", []),
            "mode": semantic.get("mode"),
            "ghk_membrana_mV": semantic.get("ghk_membrana_mV"),
        }

    def leer(self) -> dict[str, Any]:
        return self.latido()
