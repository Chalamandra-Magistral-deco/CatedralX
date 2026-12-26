"""Capa semántica VRFB lado Catolito (CatedralX = Reserva/Reposo)."""
from __future__ import annotations
from typing import Any

SCHEMA_VERSION = "vrfb_semantic_v1"
SIDE = "catolito_reserva"


def build_semantic_state(
    estado_bateria: dict[str, Any],
    hormonas: dict[str, float] | None = None,
) -> dict[str, Any]:
    corazon = estado_bateria.get("corazon") or {}
    tanques = estado_bateria.get("tanques") or {}

    potencia = float(estado_bateria.get("potencial_celda", 0.0) or 0.0)
    v4_reducido = float(corazon.get("V4_reducido_VO2", 0.0) or 0.0)
    v5_oxidado = float(corazon.get("V5_oxidado_VO2_plus", 0.0) or 0.0)

    drift = tanques.get("water_balance_drift_mL")
    flow_eff = tanques.get("flow_effective_mL_min")
    energia_ok = bool(estado_bateria.get("energia_ok", False))
    modo = estado_bateria.get("modo") or estado_bateria.get("modo_operativo") or "unknown"
    ghk_mv = estado_bateria.get("ghk_membrana_mV")

    symptoms: list[str] = []
    if not energia_ok:
        symptoms.append("agotamiento_reserva")
    if modo == "DEFENSIVO":
        symptoms.append("reposo_defensivo")
    if drift is not None and abs(float(drift)) > 100.0:
        symptoms.append("desbalance_hidrico")
    if ghk_mv is not None and float(ghk_mv) > -55.0:
        symptoms.append("despolarizacion_umbral")
    if estado_bateria.get("modo_base") == "DEFENSIVO":
        symptoms.append("base_defensiva")

    brake = (not energia_ok) or (modo == "DEFENSIVO")

    return {
        "schema": SCHEMA_VERSION,
        "side": SIDE,
        "potential_V": round(potencia, 4),
        "reserve_reduced_V4": round(v4_reducido, 4),
        "oxidized_V5": round(v5_oxidado, 4),
        "energy_ok": energia_ok,
        "mode": modo,
        "ghk_membrana_mV": ghk_mv,
        "flow_effective_mL_min": flow_eff,
        "water_balance_drift_mL": drift,
        "brake_engaged": brake,
        "symptoms": symptoms,
        "hormonas_echo": dict(hormonas or {}),
    }
