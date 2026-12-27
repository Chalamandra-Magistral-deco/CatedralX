"""Capa semántica VRFB lado Anolito (OPTIMIZE = respuesta procesada y retorno)."""
from __future__ import annotations

import math
from typing import Any

SCHEMA_VERSION = "vrfb_semantic_v2"
SIDE = "anolito_retorno"
ARQUITECTURA = {
    "tanque_catolito_propietario": "Agents",
    "tanque_catolito_origen": "Agents/task_contracts.py",
    "celda": "REASON",
    "tanque_anolito_propietario": "OPTIMIZE",
    "flujo": "Agents/Catolito -> PERCEIVE -> REASON -> OPTIMIZE/Anolito -> Agents",
}

def _invalida(symptoms: list[str]) -> None:
    if "telemetria_invalida" not in symptoms:
        symptoms.append("telemetria_invalida")

def _numero_opcional(valor: Any, symptoms: list[str]) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, bool):
        _invalida(symptoms)
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError):
        _invalida(symptoms)
        return None
    if not math.isfinite(numero):
        _invalida(symptoms)
        return None
    return numero

def _dict_seguro(valor: Any, symptoms: list[str]) -> dict[str, Any]:
    if valor is None:
        return {}
    if isinstance(valor, dict):
        return dict(valor)
    _invalida(symptoms)
    return {}

def build_semantic_state(
    estado_bateria: dict[str, Any],
    hormonas: dict[str, float] | None = None,
) -> dict[str, Any]:
    symptoms: list[str] = []
    if isinstance(estado_bateria, dict):
        estado = estado_bateria
    else:
        _invalida(symptoms)
        estado = {}

    corazon = _dict_seguro(estado.get("corazon"), symptoms)
    tanques = _dict_seguro(estado.get("tanques"), symptoms)

    potencia = _numero_opcional(estado.get("potencial_celda"), symptoms) or 0.0
    v2_reducido = _numero_opcional(corazon.get("V2_reducido"), symptoms) or 0.0
    v3_oxidado = _numero_opcional(corazon.get("V3_oxidado"), symptoms) or 0.0
    v4_reducido = _numero_opcional(corazon.get("V4_reducido_VO2"), symptoms) or 0.0
    v5_oxidado = _numero_opcional(corazon.get("V5_oxidado_VO2_plus"), symptoms) or 0.0

    drift = _numero_opcional(tanques.get("water_balance_drift_mL"), symptoms)
    flow_eff = _numero_opcional(tanques.get("flow_effective_mL_min"), symptoms)
    delta_p_kpa = _numero_opcional(tanques.get("delta_p_kPa"), symptoms)
    q_max_bomba = _numero_opcional(tanques.get("q_max_bomba_mL_min"), symptoms)
    temp_anolito = _numero_opcional(tanques.get("temp_anolito_C"), symptoms)
    temp_catolito = _numero_opcional(tanques.get("temp_catolito_C"), symptoms)
    fuga = tanques.get("leak")
    perceive_open = tanques.get("perceive_open")
    output_open = tanques.get("output_open")
    contactor = tanques.get("contactor")
    for valor in (fuga, perceive_open, output_open):
        if valor is not None and not isinstance(valor, bool):
            _invalida(symptoms)
    if contactor is not None and contactor not in ("OFF", "CHARGE", "DISCHARGE"):
        _invalida(symptoms)
    energia_ok = estado.get("energia_ok") is True
    modo_crudo = estado.get("modo") or estado.get("modo_operativo")
    modo = modo_crudo if isinstance(modo_crudo, str) and modo_crudo else "unknown"
    ghk_mv = _numero_opcional(estado.get("ghk_membrana_mV"), symptoms)

    if estado.get("reserva_ok") is not True:
        symptoms.append("agotamiento_reserva")
    if modo == "DEFENSIVO":
        symptoms.append("reposo_defensivo")
    if drift is not None and abs(drift) > 100.0:
        symptoms.append("desbalance_hidrico")
    if ghk_mv is not None and ghk_mv > -55.0:
        symptoms.append("despolarizacion_umbral")
    if estado.get("modo_base") == "DEFENSIVO":
        symptoms.append("base_defensiva")
    if fuga is True:
        symptoms.append("fuga_tanques")
    if perceive_open is True and output_open is True:
        symptoms.append("cortocircuito_hidraulico")
    if contactor in ("CHARGE", "DISCHARGE") and (
        flow_eff is None or flow_eff <= 0.0
    ):
        symptoms.append("sin_flujo")

    iones = _dict_seguro(estado.get("iones_mM"), symptoms)
    soc_anolito = _numero_opcional(estado.get("soc_anolito"), symptoms)
    soc_catolito = _numero_opcional(estado.get("soc_catolito"), symptoms)
    inventarios = _dict_seguro(estado.get("inventarios_mol"), symptoms)
    protones = _dict_seguro(estado.get("protones_mol"), symptoms)
    carga_neta = _numero_opcional(estado.get("carga_neta_C"), symptoms)
    energia_neta = _numero_opcional(estado.get("energia_neta_J"), symptoms)
    hormonas_echo = _dict_seguro(hormonas, symptoms)

    ultimo_crudo = estado.get("ultimo_paso")
    if ultimo_crudo is None or isinstance(ultimo_crudo, dict):
        ultimo_paso = dict(ultimo_crudo) if isinstance(ultimo_crudo, dict) else None
    else:
        _invalida(symptoms)
        ultimo_paso = None

    brake = (
        not energia_ok
        or modo == "DEFENSIVO"
        or any(
            sintoma in symptoms
            for sintoma in (
                "telemetria_invalida",
                "despolarizacion_umbral",
                "fuga_tanques",
                "cortocircuito_hidraulico",
                "sin_flujo",
            )
        )
    )

    return {
        "schema": SCHEMA_VERSION,
        "side": SIDE,
        "arquitectura": dict(ARQUITECTURA),
        "propietario": "OPTIMIZE",
        "rol": "respuesta procesada y retorno",
        "origen_catolito": "Agents/task_contracts.py",
        "celda": "REASON",
        "potential_V": round(potencia, 4),
        "anolito_reducido_V2": round(v2_reducido, 4),
        "anolito_oxidado_V3": round(v3_oxidado, 4),
        "catolito_reducido_V4": round(v4_reducido, 4),
        "catolito_oxidado_V5": round(v5_oxidado, 4),
        "energy_ok": energia_ok,
        "mode": modo,
        "ghk_membrana_mV": ghk_mv,
        "iones_mM": iones,
        "soc_anolito": soc_anolito,
        "soc_catolito": soc_catolito,
        "inventarios_mol": inventarios,
        "protones_mol": protones,
        "carga_neta_C": carga_neta,
        "energia_neta_J": energia_neta,
        "ultimo_paso": ultimo_paso,
        "flow_effective_mL_min": flow_eff,
        "delta_p_kPa": delta_p_kpa,
        "q_max_bomba_mL_min": q_max_bomba,
        "temp_anolito_C": temp_anolito,
        "temp_catolito_C": temp_catolito,
        "fuga_tanques": fuga if isinstance(fuga, bool) else None,
        "perceive_open": perceive_open if isinstance(perceive_open, bool) else None,
        "output_open": output_open if isinstance(output_open, bool) else None,
        "contactor": contactor if contactor in ("OFF", "CHARGE", "DISCHARGE") else None,
        "water_balance_drift_mL": drift,
        "brake_engaged": brake,
        "symptoms": symptoms,
        "hormonas_echo": hormonas_echo,
    }


def build_semantic_state_v2(estado_bateria: dict, hormonas: dict | None = None) -> dict:
    """Canon: modo != tanque. Modes: DISCHARGE / CHARGE / IDLE / FAULT."""
    soc_neg = float(estado_bateria.get("soc_anolito", 0.0) or 0.0)
    soc_pos = float(estado_bateria.get("soc_catolito", 0.0) or 0.0)
    delta_soc = float(estado_bateria.get("delta_SOC", soc_neg - soc_pos) or 0.0)
    ultimo = estado_bateria.get("ultimo_paso") or {}
    I_A = float(ultimo.get("corriente_aplicada_A", 0.0) or 0.0)

    mode = estado_bateria.get("modo_electroquimico", "IDLE")
    if mode not in ("DISCHARGE", "CHARGE", "IDLE", "FAULT"):
        mode = "IDLE"

    tanques = estado_bateria.get("tanques") or {}
    Q_neg = float(tanques.get("flow_anolito_mL_min", 0.0) or 0.0)
    Q_pos = float(tanques.get("flow_catolito_mL_min", 0.0) or 0.0)
    dP_kPa = float(tanques.get("delta_p_kPa", 0.0) or 0.0)

    energia_ok = bool(estado_bateria.get("energia_ok", False))
    balance_ok = abs(delta_soc) < 0.10
    flow_ok = True if (Q_neg == 0.0 and Q_pos == 0.0 and I_A == 0.0) else min(Q_neg, Q_pos) > 0.0
    integrity_ok = mode != "FAULT"
    authorization_ok = (
        estado_bateria.get("authorization_ok") is True
        or estado_bateria.get("ejecucion") is True
    )

    EXECUTE = (energia_ok and balance_ok and flow_ok and integrity_ok and authorization_ok and mode != "FAULT")

    symptoms = []
    if not energia_ok: symptoms.append("energia_no_ok")
    if not balance_ok: symptoms.append("desbalance_soc")
    if not flow_ok: symptoms.append("flujo_insuficiente")
    if mode == "FAULT": symptoms.append("electrochemical_fault")

    brake_engaged = (
        (not energia_ok)
        or (mode == "FAULT")
        or not balance_ok
        or not flow_ok
    )

    return {
        "schema": "vrfb_semantic_v2",
        "mode": mode,
        "electrochem": {
            "SOC_neg": round(soc_neg, 4), "SOC_pos": round(soc_pos, 4),
            "delta_SOC": round(delta_soc, 4),
            "OCV_V": round(float(estado_bateria.get("voltaje_ocv_V", 0.0) or 0.0), 4),
            "V_terminal_V": round(float(estado_bateria.get("voltaje_terminal_V", 0.0) or 0.0), 4),
            "I_A": round(I_A, 4),
            "Q_neg_mL_min": round(Q_neg, 3), "Q_pos_mL_min": round(Q_pos, 3),
            "delta_P_kPa": round(dP_kPa, 3),
            "T_C": round(float(estado_bateria.get("temperatura_c", 25.0) or 25.0), 2),
        },
        "power": {
            "P_celda_W": round(float(estado_bateria.get("P_celda_W", 0.0) or 0.0), 4),
            "P_bomba_W": round(float(estado_bateria.get("P_bomba_W", 0.0) or 0.0), 4),
            "P_neta_W": round(float(estado_bateria.get("P_neta_W", 0.0) or 0.0), 4),
        },
        "gates": {
            "energia_ok": energia_ok, "balance_ok": balance_ok, "flow_ok": flow_ok,
            "integrity_ok": integrity_ok, "authorization_ok": authorization_ok,
            "EXECUTE": EXECUTE,
        },
        "rebalanceo": dict(estado_bateria.get("rebalanceo", {"requested": False, "reason": None})),
        "symptoms": symptoms,
        "brake_engaged": brake_engaged,
        "hormonas_echo": dict(hormonas or {}),
        "time_triad": {
            "pasado": {
                "module": "MSX/cycle_manifest + state_paths.snapshot_hormonas",
                "hormones": ("glutamato_E", "cortisol_C"),
                "organ": "Sagrario",
                "role": "consolidacion_memoria",
                "glutamato_E": float((hormonas or {}).get("glutamato_E", 0.5)),
                "cortisol_C": float((hormonas or {}).get("cortisol_C", 0.3)),
            },
            "presente": {
                "module": "REASON/orchestrator + DSX/DEFENSE/guards",
                "hormones": ("noradrenalina_N", "serotonina_S"),
                "organ": "Corteza + Muro",
                "role": "decision_presente",
                "noradrenalina_N": float((hormonas or {}).get("noradrenalina_N", 0.3)),
                "serotonina_S": float((hormonas or {}).get("serotonina_S", 0.5)),
                "market_phase": (estado_bateria.get("market_phase") or "INDEFINIDO"),
                "geometry": (estado_bateria.get("geometry") or "HIPERBOLICO"),
                "senal_lateral": (estado_bateria.get("senal_lateral") or "hold"),
            },
            "futuro": {
                "module": "REASON/free_energy.py",
                "hormones": ("dopamina_D", "error_prediccion"),
                "organ": "Nave",
                "role": "proyeccion_prediccion",
                "dopamina_D": float((hormonas or {}).get("dopamina_D", 0.5)),
                "error_prediccion": float(estado_bateria.get("free_energy", 0.0) or 0.0),
            },
            "cycle": "PASADO -> PRESENTE -> FUTURO -> PASADO",
        },
        "metabolic_ring": {
            "gaba_G":        {"organ": "DSX",     "role": "inhibicion_calma",      "value": float((hormonas or {}).get("gaba_G", 0.4))},
            "glutamato_E":   {"organ": "EXTRA",   "role": "excitacion_plasticidad", "value": float((hormonas or {}).get("glutamato_E", 0.5))},
            "serotonina_S":  {"organ": "MCX",     "role": "animo_homeostasis",      "value": float((hormonas or {}).get("serotonina_S", 0.5))},
            "dopamina_D":    {"organ": "AEX",     "role": "motivacion_foco",        "value": float((hormonas or {}).get("dopamina_D", 0.5))},
            "noradrenalina_N": {"organ": "RSX",   "role": "alerta_activacion",      "value": float((hormonas or {}).get("noradrenalina_N", 0.3))},
            "cortisol_C":    {"organ": "SISTEMA", "role": "estres_adaptacion",      "value": float((hormonas or {}).get("cortisol_C", 0.3))},
        },
    }
