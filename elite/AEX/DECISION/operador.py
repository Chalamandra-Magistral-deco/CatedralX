"""Ensamblador de Operaciones (Neurona Motora Final).

Toma las señales del cerebro y las restricciones del sistema inmune para
ensamblar la intención de la operación final. Aplica histéresis (si el score
es bajo, se convierte en HOLD) y recuerda explícitamente que esta neurona
NO puede cruzar la sinapsis sin la firma criptográfica de Ed25519
(ejecucion_autorizada: False).
"""

from __future__ import annotations

import math
from typing import Any

from contracts.actions import normalizar_senal
from .black_scholes import black_scholes_greeks, black_scholes_price, implied_volatility
from .delta_neutral import DeltaNeutral
from .limites import calcular_tamano_final
from .posicion import decision_con_histeresis


def _finite_number(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return number if math.isfinite(number) else default


def _safe_size(value: Any) -> float:
    """Return a usable non-negative position-size proposal."""
    numeric_value = _finite_number(value, default=-1.0)
    return max(0.0, numeric_value)


def _observed_number(
    value: Any,
    *,
    minimum: float,
    maximum: float | None = None,
    exclusive_minimum: bool = False,
) -> float | None:
    """Return an observed finite number in range, or None if unavailable."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    if exclusive_minimum:
        if number <= minimum:
            return None
    elif number < minimum:
        return None
    if maximum is not None and number > maximum:
        return None
    return number


def score_con_signo(decision: str, fuerza: float) -> float:
    """buy es positivo, sell negativo y cualquier otra cosa 0.

    La fuerza es una magnitud en [0, 1]. Una fuerza negativa invertiría
    el signo de la decisión, así que se rechaza en vez de propagarse.
    """
    if isinstance(fuerza, bool) or not isinstance(fuerza, (int, float)):
        raise ValueError("fuerza debe ser un número real en [0, 1]")
    magnitud = float(fuerza)
    if not math.isfinite(magnitud) or not 0.0 <= magnitud <= 1.0:
        raise ValueError("fuerza debe ser finita y estar en [0, 1]")
    score = {"buy": 1.0, "sell": -1.0}.get(decision, 0.0) * magnitud
    return 0.0 if score == 0.0 else score


def ensamblar_operacion(
    score_direccional: float,
    confianza: float,
    fase: str,
    size_kelly: float,
    size_kelly_adapted: float,
    size_mcx: float,
    size_dsx: float,
    size_fe: float,
    size_expo: float,
    energia_libre: float = 0.0,
    hurst: float | None = None,
    volatilidad: float | None = None,
    precio: float | None = None,
) -> dict[str, Any]:
    """Collapse risk-size proposals into a normalized, review-only intent."""
    score = _finite_number(score_direccional)
    confidence = _finite_number(confianza, default=-1.0)
    if not 0.0 <= confidence <= 1.0:
        confidence = 0.0

    if score > 0.35:
        direction = "BUY"
    elif score < -0.35:
        direction = "SELL"
    else:
        direction = "HOLD"

    sizes = {
        "size_kelly": _safe_size(size_kelly),
        "size_kelly_adapted": _safe_size(size_kelly_adapted),
        "size_mcx": _safe_size(size_mcx),
        "size_dsx": _safe_size(size_dsx),
        "size_fe": _safe_size(size_fe),
        "size_expo": _safe_size(size_expo),
    }
    fe_val = _safe_size(energia_libre)
    limite_homeostatico = calcular_tamano_final(
        tamano_kelly=sizes["size_kelly"],
        tamano_optimizado=sizes["size_mcx"],
        limite_defensa=sizes["size_dsx"],
        energia_libre=fe_val,
        limite_exposicion=sizes["size_expo"],
    )
    final_size = min(*sizes.values(), limite_homeostatico)

    if confidence < 0.40 or direction == "HOLD":
        final_size = 0.0
        direction = "HOLD"

    signed_pos = final_size if direction == "BUY" else (-final_size if direction == "SELL" else 0.0)
    hurst_obs = _observed_number(hurst, minimum=0.0, maximum=1.0)
    volatilidad_obs = _observed_number(volatilidad, minimum=0.0)
    precio_obs = _observed_number(precio, minimum=0.0, exclusive_minimum=True)
    if hurst_obs is None or volatilidad_obs is None or precio_obs is None:
        hedge_info = {
            "disponible": False,
            "accion": "NO_DISPONIBLE",
            "razon": "valores_observados_ausentes_o_invalidos",
            "posicion_actual": round(signed_pos, 6),
        }
    else:
        hedge_info = DeltaNeutral().ajustar_hedge(
            posicion_spot=signed_pos,
            hurst=hurst_obs,
            volatilidad=volatilidad_obs,
            precio=precio_obs,
        )
        hedge_info["disponible"] = True

    if direction == "HOLD":
        decision_mode = "DEFENSIVE_HALT" if sizes["size_fe"] < 0.1 else "WATCH"
    else:
        decision_mode = (
            "TREND_LONG"
            if direction == "BUY" and fase == "TENDENCIA"
            else "MEAN_REVERSION"
        )

    canonical = normalizar_senal(direction)
    review_required = bool(final_size > 0.0 and canonical in {"buy", "sell"})
    return {
        "decision": direction,
        "decision_canonical": canonical,
        "decision_mode": decision_mode,
        "size_final": round(final_size, 4),
        "limite_homeostatico": round(limite_homeostatico, 4),
        "delta_neutral": hedge_info,
        "filtros_aplicados": {name: round(value, 4) for name, value in sizes.items()},
        "review_required": review_required,
        "requiere_autorizacion_explicita": review_required,
        "ejecucion_autorizada": False,
        "trading_enabled": False,
        "orders_created": False,
        "orders_executed": False,
    }


if __name__ == "__main__":
    import json

    operator_output = ensamblar_operacion(
        score_direccional=0.68,
        confianza=0.85,
        fase="TENDENCIA",
        size_kelly=0.15,
        size_kelly_adapted=0.12,
        size_mcx=0.10,
        size_dsx=0.08,
        size_fe=0.05,
        size_expo=0.20,
    )
    print(json.dumps(operator_output, indent=2))


def catalogo_decision_cuantitativa() -> dict[str, Any]:
    """Catálogo AEX/DECISION de funciones disponibles. No evalúa ninguna decisión."""
    return {
        "posicion_histeresis": decision_con_histeresis,
        "delta_neutral": DeltaNeutral,
        "calcular_tamano_final": calcular_tamano_final,
        "black_scholes_price": black_scholes_price,
        "black_scholes_greeks": black_scholes_greeks,
        "implied_volatility": implied_volatility,
    }
