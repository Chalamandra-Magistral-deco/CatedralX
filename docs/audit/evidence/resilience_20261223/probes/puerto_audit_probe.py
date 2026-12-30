import sys, dataclasses
sys.path.insert(0, "elite")

from REASON.schemas import SensoryInput
from PERCEIVE.percepcion import from_snapshot

fields = {f.name for f in dataclasses.fields(SensoryInput)}
required = {
    "precio_historico", "precio_actual", "gap", "inercia",
    "free_energy_prev", "dynamic_constraints", "central_dimensions_bp",
    "trpv1_dolor", "bdnf_plasticidad", "plasticidad_bloqueada",
}
missing = required - fields
assert not missing, f"Faltan campos: {missing}"

snapshot = {
    "PERCEIVE": {
        "source": "audit",
        "precio": 100.0,
        "observed_at": "2026-12-22T00:00:00-06:00",
        "historial_precios": [100.0] * 30,
        "gap": 0.01,
        "inercia": 0.2,
    },
    "DYNAMIC_CONSTRAINTS": {},
    "CENTRAL_DIMENSIONS_BP": {
        "viability_bp": 100,
        "human_value_bp": 100,
        "distribution_bp": 100,
        "resilience_bp": 100,
        "evidence_bp": 100,
    },
}

sensory = from_snapshot(snapshot)
assert isinstance(sensory, SensoryInput)
print("SensoryInput OK")
print("trpv1:", sensory.trpv1_dolor)
print("bdnf:", sensory.bdnf_plasticidad)
print("bloqueada:", sensory.plasticidad_bloqueada)
print("central:", sensory.central_dimensions_bp)
