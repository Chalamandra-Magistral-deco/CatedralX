import sys
sys.path.insert(0, "elite")

from REASON.schemas import SensoryInput
from PERCEIVE.percepcion import from_snapshot

def make_snapshot(prices):
    return {
        "PERCEIVE": {
            "source": "audit",
            "precio": float(prices[-1]),
            "observed_at": "2026-12-22T00:00:00-06:00",
            "historial_precios": prices,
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

def inspect(label, prices):
    print(f"\n===== {label} =====")
    try:
        result = from_snapshot(make_snapshot(prices))
        assert isinstance(result, SensoryInput)
        print("TYPE:", type(result).__name__)
        print("TRPV1:", result.trpv1_dolor)
        print("BDNF:", result.bdnf_plasticidad)
        print("BLOCKED:", result.plasticidad_bloqueada)
    except Exception as exc:
        print("ERROR:", type(exc).__name__, str(exc))

inspect("CONSTANTE", [100.0] * 30)
inspect("VARIABLE", [100.0 + (i % 2) * 10 for i in range(30)])
inspect("INSUFICIENTE", [100.0] * 29)
