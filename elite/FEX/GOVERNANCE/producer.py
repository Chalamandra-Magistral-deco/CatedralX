"""
CatedralX — GOVERNANCE / producer.py
Única Fuente de Verdad: ~/chalamandra/repos/CatedralX
Regla: Sin dato real = BLOCKED_MISSING_INPUT, nunca número inventado
Compatible con orchestrator.py
"""
import json

BLOCKED = "BLOCKED_MISSING_INPUT"

ESTADO_DATOS = {
    "precio_base": BLOCKED,
    "costo_infra": BLOCKED,
    "horas_ahorradas": BLOCKED,
    "tipo": BLOCKED,
    "tiene_backup": BLOCKED,
    "casos_exito": 0,
    "fuente_datos": "PENDIENTE — Simulador Económico",
    "ultima_revision": "2026-12-06"
}

def calcular_dimensiones_centrales(datos):
    salida = {}

    precio = datos.get("precio_base")
    costo = datos.get("costo_infra")
    if isinstance(precio, (int, float)) and isinstance(costo, (int, float)) and precio > 0:
        salida["viability_bp"] = max(0, min(10000, int(((precio - costo) / precio) * 10000)))
    else:
        salida["viability_bp"] = BLOCKED

    horas = datos.get("horas_ahorradas")
    if isinstance(horas, (int, float)) and horas > 0:
        salida["human_value_bp"] = max(0, min(10000, int((horas / 40) * 10000)))
    else:
        salida["human_value_bp"] = BLOCKED

    tipo = datos.get("tipo")
    if isinstance(tipo, str) and tipo != BLOCKED:
        salida["distribution_bp"] = 10000 if tipo == "PRD" else 5000
    else:
        salida["distribution_bp"] = BLOCKED

    backup = datos.get("tiene_backup")
    if isinstance(backup, bool):
        salida["resilience_bp"] = 10000 if backup else 0
    else:
        salida["resilience_bp"] = BLOCKED

    casos = datos.get("casos_exito", 0)
    if isinstance(casos, (int, float)) and casos > 0:
        salida["evidence_bp"] = min(10000, int((casos / 10) * 10000))
    else:
        salida["evidence_bp"] = BLOCKED

    return {"central_dimensions_bp": salida}


if __name__ == "__main__":
    print("=" * 60)
    print("  CATEDRALX — Dimensiones Centrales")
    print("  ✅ Ubicación: ~/chalamandra/repos/CatedralX")
    print("  ✅ Modo estricto activo")
    print("=" * 60)
    print(json.dumps(calcular_dimensiones_centrales(ESTADO_DATOS), indent=4, ensure_ascii=False))
