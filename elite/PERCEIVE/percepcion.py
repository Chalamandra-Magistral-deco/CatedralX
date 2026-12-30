"""Pórtico y Vitales (Los Pulmones / Transducción Sensorial).

Traduce los datos validados (oxígeno) al contrato sensorial (SensoryInput).
Inyecta la biología de los receptores (TRPV1, BDNF) antes de que la sangre
llegue al Cerebro (REASON).
"""
from __future__ import annotations

import math
from copy import deepcopy
from typing import Any

from REASON.schemas import SensoryInput

from .sensors import normalize_market_payload


def construir_sensory_input(payload: dict[str, Any], free_energy_prev: float = 0.0) -> SensoryInput:
    if not math.isfinite(free_energy_prev):
        raise ValueError('free_energy_prev debe ser finito')
    data = normalize_market_payload(payload)
    
    # --- QUÍMICA: Extraemos la biología calculada en sensors.py ---
    bio = data.get("sensores_biologicos", {})

    return SensoryInput(
        precio_historico=data["historial_precios"],
        precio_actual=data["precio"],
        gap=data["gap"],
        inercia=data["inercia"],
        trpv1_dolor=float(bio.get("trpv1_respuesta_hill", 0.0)),
        bdnf_plasticidad=float(bio.get("bdnf_plasticidad", 1.0)),
        plasticidad_bloqueada=bool(bio.get("plasticidad_bloqueada", False)),
        radar_alerta=data.get("radar_alerta"),
        free_energy_prev=free_energy_prev,
    )


def validar_campos_gobernanza(snapshot: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate optional governance fields without exposing caller-owned mappings."""
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot debe ser un objeto")
    dynamic_constraints = snapshot.get("DYNAMIC_CONSTRAINTS", {})
    central_dimensions_bp = snapshot.get("CENTRAL_DIMENSIONS_BP", {})
    if not isinstance(dynamic_constraints, dict):
        raise ValueError("DYNAMIC_CONSTRAINTS debe ser un objeto cuando se proporciona")
    if not isinstance(central_dimensions_bp, dict):
        raise ValueError("CENTRAL_DIMENSIONS_BP debe ser un objeto cuando se proporciona")
    if any(not isinstance(key, str) for key in dynamic_constraints):
        raise ValueError("Las claves de DYNAMIC_CONSTRAINTS deben ser cadenas")
    allowed_dimensions = {
        "viability_bp", "human_value_bp", "distribution_bp",
        "resilience_bp", "evidence_bp",
    }
    if any(not isinstance(key, str) for key in central_dimensions_bp):
        raise ValueError("Las claves de CENTRAL_DIMENSIONS_BP deben ser cadenas")
    unknown = sorted(set(central_dimensions_bp) - allowed_dimensions)
    if unknown:
        raise ValueError("CENTRAL_DIMENSIONS_BP contiene claves no canónicas: " + ", ".join(unknown))
    if any(isinstance(v, float) and not math.isfinite(v)
           for v in central_dimensions_bp.values()):
        raise ValueError('CENTRAL_DIMENSIONS_BP no finito')
    return deepcopy(dynamic_constraints), deepcopy(central_dimensions_bp)


def from_snapshot(
    snapshot: dict[str, Any],
    free_energy_prev: float = 0.0,
    freshness: dict[str, Any] | None = None,
) -> SensoryInput:
    if not isinstance(snapshot, dict):
        raise ValueError(f"snapshot debe ser un objeto; se recibió {type(snapshot).__name__}")
    perceive = snapshot.get("PERCEIVE")
    if not isinstance(perceive, dict):
        raise ValueError("snapshot debe contener una sección PERCEIVE de tipo objeto")
    dynamic_constraints, central_dimensions_bp = validar_campos_gobernanza(snapshot)
    sensory = construir_sensory_input(perceive, free_energy_prev)
    sensory.dynamic_constraints = dynamic_constraints
    sensory.central_dimensions_bp = central_dimensions_bp
    # ─── P2-1: propagar metadatos ───
    if freshness is not None:
        sensory.observed_at = freshness.get("observed_at")
        sensory.source_id = freshness.get("source")
        sensory.snapshot_signature = freshness.get("signature")
        sensory.snapshot_age_seconds = freshness.get("age_seconds")
    sig_block = snapshot.get("signature")
    if isinstance(sig_block, dict):
        sensory.snapshot_key_id = sig_block.get("key_id")
    return sensory
