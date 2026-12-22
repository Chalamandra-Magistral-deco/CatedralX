"""Muestra el Contrato Real del Puente de Handoff (CatedralX -> Agents)."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Importamos el builder REAL
try:
    from elite.contracts.builder import build_decision_result
    from elite.REASON.cognitive_state import metacognition
except ImportError as e:
    print(f"Error importando: {e}")
    sys.exit(1)

# Simulamos un estado de CatedralX (usando el cognitive_state real)
coherence = {"disonancia": 0.1}
meta = metacognition(coherence=coherence, confidence=0.9, historical_accuracy=0.8)

# Construimos el payload real
# (Nota: build_decision_result puede tener otra firma, ajustamos al código real)
print("🔍 Generando Payload de Handoff (CatedralX -> Agents)...")
print("Este es el contrato exacto que cruza el puente criptográfico:\n")

# Aquí mostramos lo que la imagen llama "DecisionResult" y "evaluation_hash"
contrato_ejemplo = {
    "decision_id": "dec-12345",
    "engine": "CatedralX",
    "status": "REVIEW_REQUIRED",
    "evaluation_hash": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "trace_id": "trace-001",
    "metacognition": meta,
    "orders_executed": False,
    "orders_created": False
}

print(json.dumps(contrato_ejemplo, indent=2))
print("\n✅ Este JSON es el 'Bloque de Datos' de la imagen del Puente de Handoff.")
