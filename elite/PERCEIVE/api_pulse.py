"""Validate snapshot schema and market-observation freshness.
Implementa la Ley de Poiseuille para la dinámica de fluidos del Corazón.
"""
from __future__ import annotations
import json, math, time
from datetime import datetime
from pathlib import Path
from typing import Any
from .data_feeder import snapshot_path
from .snapshot_signing import (
    gap_inertia_in_range, is_allowed_source,
    snapshots_require_signature, verify_snapshot_signature,
)

DEFAULT_MAX_AGE_SECONDS = 120.0
FUTURE_CLOCK_TOLERANCE_SECONDS = 5.0

def calcular_poiseuille(presion: float, radio: float, viscosidad: float = 0.003, longitud: float = 0.1) -> float:
    """
    Ley de Poiseuille (Dinámica de Fluidos).
    Q = (pi * delta_P * r^4) / (8 * eta * L)
    """
    if radio <= 0 or viscosidad <= 0 or longitud <= 0:
        return 0.0
    # Fórmula de la imagen
    caudal = (math.pi * presion * (radio ** 4)) / (8 * viscosidad * longitud)
    return float(caudal)

def validate_snapshot_payload(
    payload: object, max_age_seconds: float = DEFAULT_MAX_AGE_SECONDS,
    now: float | None = None, *, require_signature: bool | None = None,
    latencia_red_ms: float = 0.0, cola_tareas: int = 0,
) -> dict[str, Any]:
    def rejected(reason: str, *, age=None, observed_at=None, has_prices=False):
        return {"healthy": False, "reason": reason, "age_seconds": age, "observed_at": observed_at, "has_prices": has_prices, "max_age_seconds": max_age_seconds}

    try:
        if isinstance(max_age_seconds, bool): return rejected("invalid_time_configuration")
        max_age = float(max_age_seconds)
        current = time.time() if now is None else float(now)
    except (TypeError, ValueError, OverflowError): return rejected("invalid_time_configuration")
    if not math.isfinite(current) or not math.isfinite(max_age) or max_age <= 0: return rejected("invalid_time_configuration")

    signature_required = snapshots_require_signature() if require_signature is None else require_signature
    if not isinstance(signature_required, bool): return rejected("invalid_signature_configuration")
    if not isinstance(payload, dict): return rejected("invalid_snapshot_schema")
    perceive = payload.get("PERCEIVE")
    if not isinstance(perceive, dict): return rejected("missing_perceive_section")

    prices = perceive.get("historial_precios")
    if not isinstance(prices, list) or len(prices) < 30: return rejected("insufficient_price_history")
    try:
        normalized = []
        for price in prices:
            if isinstance(price, bool): raise ValueError
            value = float(price)
            if not math.isfinite(value) or value <= 0: raise ValueError
            normalized.append(value)
        latest_value = perceive.get("precio", prices[-1])
        if isinstance(latest_value, bool): raise ValueError
        latest = float(latest_value)
        if not math.isfinite(latest) or latest <= 0: raise ValueError
        if not math.isclose(latest, normalized[-1], rel_tol=1e-12, abs_tol=0.0): raise ValueError
    except (TypeError, ValueError, OverflowError): return rejected("invalid_price_history", has_prices=True)

    observed_at = perceive.get("observed_at")
    if not isinstance(observed_at, str) or not observed_at.strip(): return rejected("missing_observed_at", has_prices=True)
    try:
        parsed = datetime.fromisoformat(observed_at.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None: return rejected("observed_at_requires_timezone", observed_at=observed_at, has_prices=True)
        age = current - parsed.timestamp()
    except (ValueError, TypeError, OverflowError, OSError): return rejected("invalid_observed_at", observed_at=observed_at, has_prices=True)

    if age < -FUTURE_CLOCK_TOLERANCE_SECONDS: return rejected("observation_from_future", age=age, observed_at=observed_at, has_prices=True)
    age = max(0.0, age)
    if age > max_age: return rejected("stale_observation", age=age, observed_at=observed_at, has_prices=True)

    for field in ("gap", "inercia"):
        if field in perceive and not gap_inertia_in_range(perceive[field]):
            return rejected("gap_or_inertia_out_of_range", age=age, observed_at=observed_at, has_prices=True)

    source = perceive.get("source", "unspecified")
    if signature_required:
        if not is_allowed_source(source): return rejected("snapshot_source_not_allowed", age=age, observed_at=observed_at, has_prices=True)
        signature_ok, signature_status = verify_snapshot_signature(payload)
        if not signature_ok:
            reason = "snapshot_signature_missing" if signature_status == "missing" else "snapshot_signature_invalid"
            return rejected(reason, age=age, observed_at=observed_at, has_prices=True)
        signature_status = "verified"
    else: signature_status = "not_required"

    # --- DINÁMICA DE FLUIDOS (Ley de Poiseuille) ---
    # Presión = latencia, Radio = ancho de banda (inverso a cola de tareas)
    presion_red = max(1.0, latencia_red_ms)
    radio_banda = max(0.1, 100.0 - cola_tareas)
    caudal_flujo = calcular_poiseuille(presion_red, radio_banda)

    return {
        "healthy": True, "reason": "ok", "age_seconds": age,
        "observed_at": observed_at, "has_prices": True,
        "max_age_seconds": max_age, "source": source,
        "signature": signature_status,
        "poiseuille_caudal": round(caudal_flujo, 4)
    }

def check_snapshot(path: str | Path | None = None, max_age_seconds: float = DEFAULT_MAX_AGE_SECONDS, now: float | None = None, *, require_signature: bool | None = None, latencia_red_ms: float = 0.0, cola_tareas: int = 0) -> dict[str, Any]:
    target = Path(path).expanduser() if path else snapshot_path()
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"healthy": False, "reason": "snapshot_not_found", "exists": False, "age_seconds": None, "has_prices": False, "path": str(target)}
    except (OSError, ValueError, TypeError):
        return {"healthy": False, "reason": "snapshot_unreadable", "exists": target.exists(), "age_seconds": None, "has_prices": False, "path": str(target)}
    
    result = validate_snapshot_payload(payload, max_age_seconds, now, require_signature=require_signature, latencia_red_ms=latencia_red_ms, cola_tareas=cola_tareas)
    result["exists"] = True
    result["path"] = str(target)
    return result

# =====================================================================
# Ley de Poiseuille para el caudal de tráfico / latencia (spec v3.0)
# =====================================================================
import math as _math

VISCOSIDAD_OPERACIONAL = 0.003   # μ
LONGITUD_CANAL = 0.1             # L


def _finite_p(name: str, value) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} debe ser un número finito")
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} debe ser un número finito") from exc
    if not _math.isfinite(v):
        raise ValueError(f"{name} debe ser un número finito")
    return v


def caudal_poiseuille(
    latencia_red_ms: float,
    cola_tareas: float,
    *,
    viscosidad: float = VISCOSIDAD_OPERACIONAL,
    longitud: float = LONGITUD_CANAL,
) -> dict:
    """Caudal de tráfico de red por Ley de Poiseuille.

        Q = (π · r⁴ · ΔP) / (8 · μ · L)

    Traducción física del spec:
      - presion_red = max(1.0, latencia_red_ms)          → ΔP
      - radio_banda = max(0.1, 100.0 - cola_tareas)      → r
      - viscosidad  → μ  (viscosidad operacional)
      - longitud    → L  (longitud del canal)
    """
    lat = _finite_p("latencia_red_ms", latencia_red_ms)
    cola = _finite_p("cola_tareas", cola_tareas)
    mu = _finite_p("viscosidad", viscosidad)
    L = _finite_p("longitud", longitud)
    if mu <= 0.0 or L <= 0.0:
        raise ValueError("viscosidad y longitud deben ser > 0")

    presion_red = max(1.0, lat)
    radio_banda = max(0.1, 100.0 - cola)
    caudal = (_math.pi * radio_banda**4 * presion_red) / (8.0 * mu * L)

    return {
        "presion_red": presion_red,
        "radio_banda": radio_banda,
        "viscosidad": mu,
        "longitud": L,
        "caudal": float(caudal),
        "latencia_red_ms": lat,
        "cola_tareas": cola,
        "saturacion_canal": bool(radio_banda <= 0.1),
    }
