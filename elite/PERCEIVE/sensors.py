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
    
    if not math.isfinite(estres_estimulo):
        return 1.0
    S = max(0.0, estres_estimulo)
    
    # Fórmula de la imagen
    respuesta = (V_max * (S ** n)) / (K_d + (S ** n))
    return float(np.clip(respuesta, 0.0, 1.0))

def calcular_bdnf(trpv1_value: float, *, umbral: float = 0.3) -> dict:
    """Plasticidad BDNF desde respuesta TRPV1 (spec v3.0).

    plasticidad = 1 - trpv1  (decrece con el dolor/estrés)
    plasticidad_bloqueada = plasticidad < umbral (default 0.3)
    """
    t = max(0.0, min(1.0, _finite("trpv1_value", trpv1_value)))
    plasticidad = max(0.0, 1.0 - t)
    bloqueada = plasticidad < umbral
    return {
        "trpv1": round(t, 6),
        "plasticidad": round(plasticidad, 6),
        "umbral": umbral,
        "plasticidad_bloqueada": bool(bloqueada),
        "asimilacion_permitida": not bloqueada,
    }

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
    _bdnf = calcular_bdnf(trpv1)
    plasticidad = _bdnf["plasticidad"]

    return {
        "historial_precios": prices, "precio": current,
        "gap": features["gap"], "inercia": features["inercia"],
        "source": source, "observed_at": observed_at,
        "radar_alerta": payload.get("radar_alerta") if isinstance(payload.get("radar_alerta"), dict) else None,
        "sensores_biologicos": {
            "trpv1_respuesta_hill": round(trpv1, 4),
            "bdnf_plasticidad": round(plasticidad, 4),
            "plasticidad_bloqueada": _bdnf["plasticidad_bloqueada"]
        }
    }


def calcular_piezo2_hill(presion_kPa: float) -> float:
    """Ecuación de Hill para Piezo2 (mecanorreceptor de presión).

    Misma forma que TRPV1 pero con umbral en kPa. Saturación 1.0.
    """
    V_max = 1.0
    K_d = 2.0     # kPa umbral de activación
    n = 2.0
    if not math.isfinite(presion_kPa):
        return 1.0
    S = max(0.0, float(presion_kPa))
    return float(np.clip((V_max * (S ** n)) / (K_d + (S ** n)), 0.0, 1.0))


def leer_estimulo_bus(bus_hal) -> dict:
    """Lee el bus físico y devuelve estimulos + saturaciones Hill.

    No sustituye a normalize_market_payload (que sigue siendo la entrada
    de mercado); es una fuente física opcional para cuando hay hardware.
    """
    stim = bus_hal.read_stimulus()
    trpv1 = calcular_trpv1_hill(max(0.0, (stim.trpv1_temp_C - 25.0) / 18.0))
    piezo2 = calcular_piezo2_hill(stim.piezo2_pressure_kPa)
    return {
        "raw": stim.to_dict(),
        "trpv1_respuesta_hill": round(trpv1, 4),
        "piezo2_respuesta_hill": round(piezo2, 4),
        "bdnf_plasticidad": round(calcular_bdnf(trpv1)["plasticidad"], 4),
        "plasticidad_bloqueada": calcular_bdnf(trpv1)["plasticidad_bloqueada"],
    }


TRPV1_VMAX = 1.0
TRPV1_KD = 0.35
TRPV1_N = 3.0



import math as _math
def _finite(name, value):
    if isinstance(value, bool):
        raise ValueError(f"{name} debe ser un número finito")
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} debe ser un número finito") from exc
    if not _math.isfinite(v):
        raise ValueError(f"{name} debe ser un número finito")
    return v



def trpv1(volatilidad: float, *, Vmax: float = TRPV1_VMAX,
          Kd: float = TRPV1_KD, n: float = TRPV1_N) -> float:
    """Respuesta TRPV1 por ecuación de Hill (spec v3.0)."""
    s = _finite("volatilidad", volatilidad)
    if s < 0.0:
        raise ValueError("volatilidad no puede ser negativa")
    kd = _finite("Kd", Kd)
    nn = _finite("n", n)
    if kd <= 0.0 or nn <= 0.0:
        raise ValueError("Kd>0 y n>0")
    if s == 0.0:
        return 0.0
    sn = s ** nn
    return float(Vmax * sn / (kd + sn))
