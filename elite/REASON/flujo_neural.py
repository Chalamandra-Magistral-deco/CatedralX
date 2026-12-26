"""
Flujo neural: el corazón que coordina todos los neurotransmisores.

Integra:
- Las 5 hormonas reales de affective.py
- Los 3 neurotransmisores de neurotransmisores.py
- Los umbrales de hormonas.json
- Los guards de DSX/DEFENSE/guards.py

Produce un dictamen unificado de flujo neural.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from REASON.affective import estado_afectivo, _AFFECTIVE_DEFAULTS
from REASON.neurotransmisores import flujo_neto
from OPTIMIZE.state_paths import canonical_state_path




def cargar_hormonas() -> dict[str, Any]:
    """Carga hormonas.json. Si no existe, usa los defaults de affective.py.

    La ruta se resuelve en cada llamada para respetar overrides runtime de
    CATEDRALX_STATE_PATH (fixtures de tests, aislamiento de estado).
    """
    path = canonical_state_path()
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        # Adaptador: canonico usa concentracion_actual, legacy usa hormonas
        if isinstance(data, dict) and "hormonas" not in data and "concentracion_actual" in data:
            conc = data.get("concentracion_actual") or {}
            # Fusionamos los defaults de affective.py con lo leído en disco.
            # Así no perdemos las nuevas hormonas (GABA, Glutamato, Noradrenalina)
            # si el archivo en disco es legacy.
            merged = {k: {"default": float(v)} for k, v in _AFFECTIVE_DEFAULTS.items()}
            for k, v in conc.items():
                if isinstance(v, (int, float)):
                    merged[k] = {"default": float(v)}
            return {
                "hormonas": merged,
                "umbrales": data.get("umbrales", {
                    "flujo_minimo_ejecucion": 0.0,
                    "gaba_maximo_para_ejecutar": 0.7,
                    "cortisol_maximo_para_ejecutar": 0.7,
                    "glutamato_minimo_para_ejecutar": 0.3,
                }),
            }
        return data
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            "hormonas": {
                k: {"default": v}
                for k, v in _AFFECTIVE_DEFAULTS.items()
            },
            "umbrales": {
                "flujo_minimo_ejecucion": 0.0,
                "gaba_maximo_para_ejecutar": 0.7,
                "cortisol_maximo_para_ejecutar": 0.7,
                "glutamato_minimo_para_ejecutar": 0.3,
            },
        }


def evaluar_flujo(hormonas: dict[str, float] | None = None) -> dict[str, Any]:
    """
    Evalúa el flujo neural completo.
    
    Args:
        hormonas: dict con concentraciones. Si es None, usa defaults.
    
    Returns:
        Dictamen con excitación, inhibición, flujo_neto y decisión.
    """
    config = cargar_hormonas()
    defaults = {
        k: v.get("default", 0.5)
        for k, v in config["hormonas"].items()
    }
    h = {**defaults, **(hormonas or {})}

    # 1. Estado afectivo (de affective.py)
    afectivo = estado_afectivo(h)

    # 2. Flujo neural (de neurotransmisores.py)
    flujo = flujo_neto(
        glutamato=h.get("glutamato_E", defaults.get("glutamato_E", 0.5)),
        noradrenalina=h.get("noradrenalina_N", defaults.get("noradrenalina_N", 0.3)),
        dopamina=h.get("dopamina_D", defaults.get("dopamina_D", 0.5)),
        gaba=h.get("gaba_G", defaults.get("gaba_G", 0.4)),
        cortisol=h.get("cortisol_C", defaults.get("cortisol_C", 0.3)),
        serotonina=h.get("serotonina_S", defaults.get("serotonina_S", 0.5)),
    )

    # 3. Guards de umbral
    umbrales = config["umbrales"]
    # Añadimos el guard de Adrenalina (Circuit Breaker - Imagen Telemetría)
    adrenalina_actual = h.get("adrenalina_A", 0.4)
    
    guards = {
        "gaba_ok": h.get("gaba_G", 0.4) <= umbrales["gaba_maximo_para_ejecutar"],
        "cortisol_ok": h.get("cortisol_C", 0.3) <= umbrales["cortisol_maximo_para_ejecutar"],
        "glutamato_ok": h.get("glutamato_E", 0.5) >= umbrales["glutamato_minimo_para_ejecutar"],
        "adrenalina_ok": adrenalina_actual < 0.8, # Si supera 0.8, el circuito se rompe
    }

    # 4. Decisión final
    ejecucion_permitida = (
        flujo["ejecucion_permitida"]
        and all(guards.values())
    )

    return {
        "hormonas_actuales": h,
        "afectivo": afectivo,
        "flujo": flujo,
        "guards": guards,
        "ejecucion_permitida": ejecucion_permitida,
        "razon_bloqueo": (
            None if ejecucion_permitida
            else [k for k, v in guards.items() if not v] + (
                [] if flujo["ejecucion_permitida"] else ["flujo_insuficiente"]
            )
        ),
        "circuit_breaker_alerta": adrenalina_actual >= 0.8,
    }


if __name__ == "__main__":
    print("═" * 60)
    print("  FLUJO NEURAL — CATEDRALX")
    print("═" * 60)

    # Escenario 1: estado por defecto
    print("\n[1] Estado por defecto:")
    print(json.dumps(evaluar_flujo({}), indent=2, ensure_ascii=False))

    # Escenario 2: alta excitación (glutamato alto)
    print("\n[2] Alta excitación:")
    print(json.dumps(evaluar_flujo({
        "glutamato_E": 0.9,
        "noradrenalina_N": 0.8,
        "dopamina_D": 0.9,
    }), indent=2, ensure_ascii=False))

    # Escenario 3: alta inhibición (GABA + cortisol altos)
    print("\n[3] Alta inhibición:")
    print(json.dumps(evaluar_flujo({
        "gaba_G": 0.9,
        "cortisol_C": 0.9,
    }), indent=2, ensure_ascii=False))
