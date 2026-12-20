#!/usr/bin/env python3
"""Daemon RSX: reads perceived data and records the reasoning state."""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from DSX.DEFENSE import defense
from DSX.DEFENSE.guardian_ram import (
    NodoInfraestructura, calcular_reequilibrio,
    uso_ram_porcentaje, uso_cpu_porcentaje,
    hay_suficiente_recurso,  # compatibilidad con test_resource_monitor.py
)
from REASON.orchestrator import execute_cycle
from REASON.schemas import SensoryInput

from PERCEIVE.api_pulse import validate_snapshot_payload
from PERCEIVE.data_feeder import snapshot_path
from PERCEIVE.percepcion import from_snapshot

RITMO_SEGUNDOS = 15
SNAPSHOT_PATH = snapshot_path()
logger = logging.getLogger("rsx.bunker")


class BunkerDaemon:
    """Continuously process validated snapshots through the shared engine."""

    def __init__(self, ritmo: int = RITMO_SEGUNDOS) -> None:
        if isinstance(ritmo, bool) or not isinstance(ritmo, int) or ritmo <= 0:
            raise ValueError("ritmo must be a positive integer number of seconds")
        self.ritmo = ritmo

    async def heartbeat(self) -> None:
        logger.info("RSX heartbeat started")
        while True:
            # --- FÍSICA: ALGORITMO DE REEQUILIBRIO INVERSO ---
            # Monitoreo Continuo de Infraestructura
            ram_pct = uso_ram_porcentaje()
            cpu_pct = uso_cpu_porcentaje()
            if ram_pct >= 85.0 or cpu_pct >= 90.0:
                logger.warning(
                    "Saturación independiente detectada (RAM=%.1f%%, CPU=%.1f%%). Throttling local.",
                    ram_pct,
                    cpu_pct,
                )
                await asyncio.sleep(30)
                continue
            nodo_local = NodoInfraestructura(
                nodo_id="local_node",
                uso_ram=ram_pct / 100.0,
                uso_cpu=cpu_pct / 100.0,
            )
            reequilibrio = calcular_reequilibrio([nodo_local])
            
            if reequilibrio["accion"] == "THROTTLING":
                logger.warning("Saturación crítica. Throttling local activado: %s", reequilibrio)
                await asyncio.sleep(30)
                continue
            elif reequilibrio["accion"] == "MIGRAR":
                logger.info("Reequilibrio: Migrando carga a %s", reequilibrio["nodo_destino"])
                # (Aquí iría la lógica de red real)
            try:
                self._ciclo()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Error in RSX cycle")
            await asyncio.sleep(self.ritmo)

    def _ciclo(self) -> dict[str, Any] | None:
        panic_path = Path(defense.PATH_PANIC).expanduser()
        if panic_path.exists():
            logger.error("Emergency panic marker active; CatedralX cycle skipped: %s", panic_path)
            return None

        snapshot = self._leer_snapshot()
        if not snapshot:
            logger.debug("No PERCEIVE snapshot available")
            return None
        freshness = validate_snapshot_payload(snapshot)
        if not freshness["healthy"]:
            raise ValueError("Snapshot rechazado: " + str(freshness["reason"]))

        sensory = self._construir_entrada(snapshot)
        state = execute_cycle(sensory)
        snapshot["REASON"] = {
            "cycle_id": state.percepcion_espacial.get("cycle_id"),
            "decision": state.decision,
            "confianza": state.confianza,
            "signal_strength": state.confianza,
            "signal_strength_is_probability": False,
            "regime": state.regimen,
            "combined_signal": state.señal_combinada,
            "hurst": state.percepcion_espacial.get("hurst", 0.5),
            "free_energy": state.free_energy,
            "hamiltoniano": state.hamiltoniano,
            "energia_cognitiva": state.energia_cognitiva,
            "giroscopio": state.giroscopio,
            "razon_anarmonica": state.razon_anarmonica,
            "analisis_financiero": state.percepcion_espacial.get("analisis_financiero", {}),
            "trading_enabled": False,
            "orders_created": False,
            "orders_executed": False,
        }
        source = snapshot.get("PERCEIVE", {}).get("source", "unknown")
        logger.info(
            "%s | price: %,.8g | decision: %s | hurst: %.3f",
            source, sensory.precio_actual, state.decision,
            state.percepcion_espacial.get("hurst", 0.5),
        )
        return snapshot

    @staticmethod
    def _leer_snapshot() -> dict[str, Any]:
        try:
            payload = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            return {}
        return payload if isinstance(payload, dict) else {}

    @staticmethod
    def _construir_entrada(snapshot: dict[str, Any]) -> SensoryInput:
        return from_snapshot(snapshot)


async def main() -> None:
    await BunkerDaemon().heartbeat()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("RSX heartbeat stopped")
