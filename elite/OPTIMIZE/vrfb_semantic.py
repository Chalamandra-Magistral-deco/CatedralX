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

    ultimo_crudo = estado.get("ultimo_paso")
    if ultimo_crudo is None or isinstance(ultimo_crudo, dict):
        ultimo_paso = dict(ultimo_crudo) if isinstance(ultimo_crudo, dict) else None
    else:
        _invalida(symptoms)
        ultimo_paso = None

    brake = (
        not energia_ok
        or modo == "DEFENSIVO"
        or "telemetria_invalida" in symptoms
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
        "iones_mM": _dict_seguro(estado.get("iones_mM"), symptoms),
        "soc_anolito": _numero_opcional(estado.get("soc_anolito"), symptoms),
        "soc_catolito": _numero_opcional(estado.get("soc_catolito"), symptoms),
        "inventarios_mol": _dict_seguro(estado.get("inventarios_mol"), symptoms),
        "protones_mol": _dict_seguro(estado.get("protones_mol"), symptoms),
        "carga_neta_C": _numero_opcional(estado.get("carga_neta_C"), symptoms),
        "energia_neta_J": _numero_opcional(estado.get("energia_neta_J"), symptoms),
        "ultimo_paso": ultimo_paso,
        "flow_effective_mL_min": flow_eff,
        "water_balance_drift_mL": drift,
        "brake_engaged": brake,
        "symptoms": symptoms,
        "hormonas_echo": _dict_seguro(hormonas, symptoms),
    }
