"""Transducción Sensorial (TRPV1 y BDNF).

Valida los datos del mercado y calcula el dolor operacional (TRPV1)
usando la Ecuación de Hill. Si el estrés es crónico, la plasticidad
(BDNF) decae, bloqueando la asimilación de nuevas estrategias.
Nunca inventa precios faltantes.
"""
from __future__ import annotations
import math
from typing import Any
import numpy as np
from .snapshot_signing import gap_inertia_in_range

def validate_price_history(values: Any, minimum: int = 30) -> list[float]:
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum < 1:
        raise ValueError("minimum must be a positive integer")
    if not isinstance(values, (list, tuple)):
        raise ValueError("price history must be a list or tuple")
    if len(values) < minimum:
        raise ValueError(f"at least {minimum} prices required; received {len(values)}")
    result: list[float] = []
    for index, value in enumerate(values):
        if isinstance(value, bool): raise ValueError(f"price[{index}] must be positive and finite")
        try: price = float(value)
        except (TypeError, ValueError, OverflowError) as exc: raise ValueError(f"price[{index}] must be positive and finite") from exc
        if not math.isfinite(price) or price <= 0: raise ValueError(f"price[{index}] must be positive and finite")
        result.append(price)
    return result

def calcular_trpv1_hill(estres_estimulo: float) -> float:
    """
    Ecuación de Hill (Transducción Sensorial).
    Respuesta = (Vmax * [S]^n) / (Kd + [S]^n)
    """
    V_max = 1.0 # Respuesta máxima
    K_d = 0.05 # Constante de disociación (sensibilidad al dolor)
    n = 2.0    # Coeficiente de Hill (cooperatividad)
    
    S = max(0.0, estres_estimulo)
    
    # Fórmula de la imagen
    respuesta = (V_max * (S ** n)) / (K_d + (S ** n))
    return float(np.clip(respuesta, 0.0, 1.0))

def calcular_bdnf(estres_acumulado: float) -> float:
    return max(0.0, 1.0 - (estres_acumulado * 1.5))

def normalize_market_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict): raise ValueError("payload must be object")
    raw_history = payload.get("historial_precios", payload.get("historico"))
    if raw_history is None: raise ValueError("missing price history")
    prices = validate_price_history(raw_history)
    
    current_raw = payload.get("precio")
    if current_raw is None: current = prices[-1]
    else:
        if isinstance(current_raw, bool): raise ValueError("precio must be positive")
        try: current = float(current_raw)
        except (TypeError, ValueError, OverflowError) as exc: raise ValueError("precio must be positive") from exc
        if not math.isfinite(current) or current <= 0: raise ValueError("precio must be positive")
        if not math.isclose(prices[-1], current, rel_tol=1e-12, abs_tol=0.0): prices.append(current)

    features: dict[str, float] = {}
    for field in ("gap", "inercia"):
        raw = payload.get(field, 0.0)
        if isinstance(raw, bool): raise ValueError(f"{field} must be numeric")
        try: value = float(raw)
        except (TypeError, ValueError, OverflowError) as exc: raise ValueError(f"{field} numeric") from exc
        if not math.isfinite(value) or not gap_inertia_in_range(value): raise ValueError(f"{field} finite [-1,1]")
        features[field] = value

    source = payload.get("source", "unspecified")
    if not isinstance(source, str) or not source.strip(): raise ValueError("source non-empty")
    observed_at = payload.get("observed_at")
    if observed_at is not None and (not isinstance(observed_at, str) or not observed_at.strip()):
        raise ValueError("observed_at non-empty")

    # --- TRANSDUCCIÓN SENSORIAL (Ecuación de Hill) ---
    if len(prices) >= 2:
        returns = [(prices[i] - prices[i-1]) / prices[i-1] for i in range(1, len(prices))]
        volatilidad = float(np.std(returns))
    else:
        volatilidad = 0.0
    
    trpv1 = calcular_trpv1_hill(volatilidad * 10.0) # Escalamos para el estímulo
    plasticidad = calcular_bdnf(trpv1)

    return {
        "historial_precios": prices, "precio": current,
        "gap": features["gap"], "inercia": features["inercia"],
        "source": source, "observed_at": observed_at,
        "radar_alerta": payload.get("radar_alerta") if isinstance(payload.get("radar_alerta"), dict) else None,
        "sensores_biologicos": {
            "trpv1_respuesta_hill": round(trpv1, 4),
            "bdnf_plasticidad": round(plasticidad, 4),
            "plasticidad_bloqueada": plasticidad < 0.3
        }
    }
