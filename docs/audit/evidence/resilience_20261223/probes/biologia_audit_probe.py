import sys
sys.path.insert(0, "elite")

from PERCEIVE.sensors import normalize_market_payload, calcular_trpv1_hill, calcular_bdnf
from PERCEIVE.percepcion import from_snapshot

# Hill / BDNF directo
for estres in [0.0, 0.2, 0.5, 0.8, 1.0]:
    trpv1 = calcular_trpv1_hill(estres)
    bdnf = calcular_bdnf(trpv1)
    print(estres, "trpv1=", round(trpv1, 4), "bdnf=", round(bdnf, 4), "bloqueada=", bdnf < 0.3)

# Serie con variación fuerte
precios = [100.0]
for i in range(1, 31):
    precios.append(100.0 * (1.0 + (0.05 if i % 2 else -0.05)))

snapshot = {
    "PERCEIVE": {
        "source": "audit",
        "precio": precios[-1],
        "observed_at": "2026-12-22T00:00:00-06:00",
        "historial_precios": precios,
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
print("cycle trpv1:", sensory.trpv1_dolor)
print("cycle bdnf:", sensory.bdnf_plasticidad)
print("cycle bloqueada:", sensory.plasticidad_bloqueada)
