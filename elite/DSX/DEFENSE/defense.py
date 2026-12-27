"""Adrenalina y Cortisol (Respuesta de Huida).

Monitorea el riesgo compuesto (RAM + código). Si el peligro es extremo,
activa el archivo `.panic` (Circuit Breaker) para abortar todas las órdenes.
También limita la tasa de peticiones para evitar ataques de agotamiento.
"""

import math
import os
import time
from pathlib import Path
from typing import Any

import psutil

# One configurable source of truth shared by defense and order-generation code.
PATH_PANIC = Path(
    os.path.expanduser(
        os.environ.get("CATEDRALX_PANIC_PATH", "~/.local/state/chalamandra/catedralx/.panic")
    )
)


def riesgo_compuesto(riesgo_ram: float, riesgo_codigo: float) -> float:
    """Combine RAM and code risk with the system's configured weights."""
    return 0.55 * riesgo_ram + 0.45 * riesgo_codigo


def riesgo_ram_monitor() -> float:
    """Return RAM pressure normalized to one at 90 percent usage."""
    uso = psutil.virtual_memory().percent
    return max(0.0, min(1.0, uso / 90.0))


def limitar_tasa(
    timestamps: list[float],
    max_calls: int = 10,
    ventana: int = 60,
) -> bool:
    """Record a call and report whether the rolling limit is reached."""
    from DSX.DEFENSE.lateral_core import rate_limited
    return rate_limited(timestamps, max_calls, ventana)


def _panic_path() -> Path:
    """Resolve the current shared panic path, including test/runtime overrides."""
    return Path(PATH_PANIC).expanduser()


def activar_panic(reason: str = "RIESGO_ALTO") -> None:
    """Create the global panic marker with the supplied reason."""
    path = _panic_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(reason), encoding="utf-8")


def desactivar_panic() -> None:
    """Remove the global panic marker when it exists."""
    path = _panic_path()
    if path.exists():
        path.unlink()


def estado_defensivo(estado_sistema: dict[str, Any]) -> dict[str, Any]:
    """Return normalized risk details and current blocking state.

    La entropía debe venir normalizada en [0, 1]. Si falta o es inválida,
    el estado defensivo bloquea: desconocido no equivale a riesgo medio.
    """
    riesgo_ram = riesgo_ram_monitor()
    entropia = estado_sistema.get("entropia") if isinstance(estado_sistema, dict) else None
    if (
        isinstance(entropia, bool)
        or not isinstance(entropia, (int, float))
        or not math.isfinite(float(entropia))
        or not 0.0 <= float(entropia) <= 1.0
    ):
        return {
            "riesgo_total": 1.0,
            "riesgo_ram": round(riesgo_ram, 4),
            "riesgo_codigo": None,
            "bloqueo_activo": True,
            "panic_activo": _panic_path().exists(),
            "razon": "entropia_invalida",
        }
    riesgo_codigo = float(entropia)
    total = riesgo_compuesto(riesgo_ram, riesgo_codigo)
    return {
        "riesgo_total": round(total, 4),
        "riesgo_ram": round(riesgo_ram, 4),
        "riesgo_codigo": round(riesgo_codigo, 4),
        "bloqueo_activo": total > 0.85,
        "panic_activo": _panic_path().exists(),
        "razon": None,
    }
