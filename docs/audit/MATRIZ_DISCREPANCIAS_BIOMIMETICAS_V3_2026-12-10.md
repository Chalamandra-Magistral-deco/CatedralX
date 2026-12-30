# Matriz de discrepancias — Especificaciones Biomiméticas v3.0
Fecha: 2026-12-10 · Rama: main · Método: grep + lectura de encabezados (evidencia, no suposición)

| ID | Afirmación | Ubicación citada | Evidencia | Función real | Clasificación |
|---|---|---|---|---|---|
| DX-B01 | ML-KEM-768 / fluido biométrico en tiempo real | §V; MSX/provenance.py, GOVERNANCE/producer.py | grep -rniE "ml[-_]?kem|kyber|liboqs|oqs|pqc|post.?quantum" elite/ requirements*.txt → SIN EVIDENCIA | provenance.py: SHA-256 de procedencia (solo observación); producer.py: compuerta fail-closed de datos | ROADMAP / no implementado |
| DX-B02 | Consolidación/neguentropía: apagar si uso <10% | §IV | grep -rniE "neguentrop|consolidat|apagar|shutdown" resource_governor.py dynamic_constraints.py → SIN EVIDENCIA | dynamic_constraints.py: frenado (MANTENIMIENTO/FRENO/MODULARIZAR), no apagado | ROADMAP / no implementado |

## Verificado como real (sin cambio)
Energía libre (free_energy.py) · Hurst (hurst_analyzer.py) · Separación de poderes (contracts+DSX+aceptación independiente) · Ofuscación (f_codec.py) · Integridad RAM (guardian_ram.py) · Frenado homeostático (dynamic_constraints.py).

## Acción recomendada
Re-etiquetar §V (ML-KEM/biométrico) y el bullet de consolidación de §IV como "Roadmap / no implementado". No borrar: conservar la visión, pero en tiempo futuro.
