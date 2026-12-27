"""Leyes biomiméticas canónicas: Poiseuille (corazón) + Hill (pulmón).

Nernst ya está en homeostasis.calcular_nernst; aquí solo se expone
una versión de paridad para tests y validación de convención.
"""
from __future__ import annotations
import math
from typing import Any

R = 8.314462618
F = 96485.33212
E0_CELDA_VRFB = 1.26
N_ELECTRONES = 1.0


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} debe ser un número finito")
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} debe ser un número finito") from exc
    if not math.isfinite(v):
        raise ValueError(f"{name} debe ser un número finito")
    return v


def _unit(name: str, value: Any) -> float:
    return min(1.0, max(0.0, _finite(name, value)))


def nernst_celda(soc: float, *, T_K: float = 298.15, e0: float = E0_CELDA_VRFB) -> float:
    """OCV VRFB de referencia desde SoC normalizado 0..1 (paridad con homeostasis)."""
    s = min(1.0 - 1e-4, max(1e-4, _unit("soc", soc)))
    t = _finite("T_K", T_K)
    if t <= 0:
        raise ValueError("T_K debe ser positivo")
    return float(e0 - (R * t / (N_ELECTRONES * F)) * math.log((1.0 - s) / s))


def hill_response(S: float, *, Vmax: float = 1.0, Kd: float = 0.5, n: float = 2.0) -> float:
    s = _finite("S", S)
    if s < 0.0:
        raise ValueError("S no puede ser negativo")
    vmax, kd, nn = _finite("Vmax", Vmax), _finite("Kd", Kd), _finite("n", n)
    if kd <= 0.0 or nn <= 0.0 or vmax < 0.0:
        raise ValueError("Kd>0, n>0, Vmax>=0")
    if s == 0.0:
        return 0.0
    sn = s ** nn
    return float(vmax * sn / (kd + sn))


def caudal_poiseuille(delta_p: float, radio: float, viscosidad: float, longitud: float) -> float:
    dp = _finite("delta_p", delta_p)
    r = _finite("radio", radio)
    mu = _finite("viscosidad", viscosidad)
    L = _finite("longitud", longitud)
    if dp < 0.0 or r <= 0.0 or mu <= 0.0 or L <= 0.0:
        raise ValueError("parámetros Poiseuille inválidos")
    return float(math.pi * r**4 * dp / (8.0 * mu * L))


def bomba_corazon(demanda: float, saturacion: float, *,
                  r_base: float = 0.01, mu: float = 0.003, L: float = 0.1,
                  dp_max: float = 1.0) -> dict[str, Any]:
    """Corazón-bomba con throttling por saturación (vasoconstricción fisiológica)."""
    dem = _unit("demanda", demanda)
    sat = _unit("saturacion", saturacion)
    r_eff = r_base * (1.0 - 0.6 * sat)
    dp = dp_max * max(0.05, dem)
    q = caudal_poiseuille(dp, r_eff, mu, L)
    return {
        "caudal": q,
        "radio_efectivo": r_eff,
        "delta_p": dp,
        "saturacion": sat,
        "throttled": bool(sat > 0.7),
        "throttle_factor": 1.0 - 0.6 * sat,
    }

import math as _math

def _numero_finito(nombre, valor):
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser finito")
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{nombre} debe ser finito") from exc
    if not _math.isfinite(numero):
        raise ValueError(f"{nombre} debe ser finito")
    return numero

def caudal_requerido_mL_min(corriente_A, concentracion_reactivo_M, utilizacion):
    corriente = abs(_numero_finito("corriente_A", corriente_A))
    concentracion = _numero_finito("concentracion_reactivo_M", concentracion_reactivo_M)
    uso = _numero_finito("utilizacion", utilizacion)
    if concentracion <= 0.0 or not 0.0 < uso <= 1.0:
        raise ValueError("concentración positiva y utilización en (0, 1]")
    return float(corriente / (96485.0 * concentracion * uso) * 60000.0)

def corriente_maxima_por_caudal_A(caudal_mL_min, concentracion_reactivo_M, utilizacion):
    caudal = _numero_finito("caudal_mL_min", caudal_mL_min)
    concentracion = _numero_finito("concentracion_reactivo_M", concentracion_reactivo_M)
    uso = _numero_finito("utilizacion", utilizacion)
    if caudal < 0.0 or concentracion <= 0.0 or not 0.0 < uso <= 1.0:
        raise ValueError("caudal >= 0, concentración positiva y utilización en (0, 1]")
    return float(caudal / 60000.0 * 96485.0 * concentracion * uso)

def caudal_maximo_poiseuille_mL_min(dp_max_Pa, radio_m, viscosidad_Pa_s, longitud_m):
    return float(caudal_poiseuille(dp_max_Pa, radio_m, viscosidad_Pa_s, longitud_m) * 60000000.0)

def delta_p_poiseuille_Pa(caudal_mL_min, radio_m, viscosidad_Pa_s, longitud_m):
    caudal = _numero_finito("caudal_mL_min", caudal_mL_min)
    radio = _numero_finito("radio_m", radio_m)
    viscosidad = _numero_finito("viscosidad_Pa_s", viscosidad_Pa_s)
    longitud = _numero_finito("longitud_m", longitud_m)
    if caudal < 0.0 or radio <= 0.0 or viscosidad <= 0.0 or longitud <= 0.0:
        raise ValueError("parámetros Poiseuille inválidos")
    return float(8.0 * viscosidad * longitud * (caudal / 60000000.0)
                 / (_math.pi * radio**4))
