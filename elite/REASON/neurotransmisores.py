"""
Neurotransmisores del sistema excitatorio-inhibitorio.

Implementa los 3 neurotransmisores que cierran el ciclo del blueprint:
- Glutamato: drive excitatorio (abre canales catiónicos)
- GABA: veto inhibitorio (abre canales de Cl-)
- Noradrenalina: modulador de atención (focus por evento)

Honestidad (nivel B): la topología funcional es real (excitación vs
inhibición), pero los coeficientes NO están calibrados con datos
biológicos. No se debe presentar como "simulación neuroquímica literal".
"""
from __future__ import annotations

import math
from typing import Any


def _unit(name: str, value: Any) -> float:
    """Valida y acota al rango [0, 1]."""
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} debe ser numérico") from exc
    if not math.isfinite(v):
        raise ValueError(f"{name} debe ser finito")
    return min(1.0, max(0.0, v))


def glutamato_drive(
    glutamato: float,
    noradrenalina: float,
    dopamina: float,
) -> float:
    """
    Drive excitatorio = glutamato × (1 + noradrenalina) × dopamina.
    
    Racional:
    - Glutamato abre canales catiónicos → drive base
    - Noradrenalina amplifica (atención → más drive)
    - Dopamina modula (motivación → más drive)
    
    Resultado en [0, 1].
    """
    g = _unit("glutamato", glutamato)
    n = _unit("noradrenalina", noradrenalina)
    d = _unit("dopamina", dopamina)
    raw = g * (1.0 + n) * d
    return _unit("drive", raw)


def gaba_inhibicion(
    gaba: float,
    cortisol: float,
) -> float:
    """
    Inhibición = GABA × (1 + cortisol).
    
    Racional:
    - GABA abre canales de Cl- → hiperpolariza
    - Cortisol amplifica (estrés → más inhibición)
    
    Resultado en [0, 1].
    """
    g = _unit("gaba", gaba)
    c = _unit("cortisol", cortisol)
    raw = g * (1.0 + c)
    return _unit("inhibicion", raw)


def flujo_neto(
    glutamato: float,
    noradrenalina: float,
    dopamina: float,
    gaba: float,
    cortisol: float,
    serotonina: float,
) -> dict[str, Any]:
    """
    Flujo neural neto = excitación - inhibición + estabilidad.
    
    Serotonina suma un margen de estabilidad (amortigua oscilación).
    Resultado:
      flujo > umbral → "EXCITADO" (puede ejecutar)
      flujo ≈ umbral → "NEUTRO" (requiere revisión)
      flujo < umbral → "INHIBIDO" (bloqueado)
    """
    excitacion = glutamato_drive(glutamato, noradrenalina, dopamina)
    inhibicion = gaba_inhibicion(gaba, cortisol)
    estabilidad = _unit("serotonina", serotonina) * 0.15

    flujo = excitacion - inhibicion + estabilidad

    if flujo > 0.1:
        estado = "EXCITADO"
    elif flujo > -0.1:
        estado = "NEUTRO"
    else:
        estado = "INHIBIDO"

    return {
        "excitacion": round(excitacion, 4),
        "inhibicion": round(inhibicion, 4),
        "estabilidad": round(estabilidad, 4),
        "flujo_neto": round(flujo, 4),
        "estado": estado,
        "ejecucion_permitida": estado == "EXCITADO",
    }


def atencion_por_evento(
    noradrenalina_base: float,
    magnitud_evento: float,
    decay_ciclos: int = 0,
    half_life: int = 12,
) -> float:
    """
    Noradrenalina modulada por evento con decaimiento exponencial.
    
    Fórmula: N(t) = base + magnitud × 0.5^(t/half_life)
    
    Es la misma ecuación que decay_gain en homeostasis_lqr.py.
    """
    base = _unit("noradrenalina_base", noradrenalina_base)
    mag = _unit("magnitud_evento", magnitud_evento)
    if decay_ciclos < 0:
        raise ValueError("decay_ciclos no puede ser negativo")
    if half_life <= 0:
        raise ValueError("half_life debe ser positivo")

    factor_decay = 0.5 ** (decay_ciclos / half_life)
    n = base + mag * factor_decay
    return _unit("noradrenalina_resultante", n)
