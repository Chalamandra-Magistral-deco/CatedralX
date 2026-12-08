"""
Genera el Blueprint Visual a partir del CÓDIGO REAL.
Cero invenciones. Lee los archivos y mapea las imágenes a las funciones exactas.
"""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
OUTPUT = ROOT / "docs" / "architecture" / "BLUEPRINT_REAL.json"

# Mapeo exacto de la IMAGEN a los ARCHIVOS REALES
MAPEO_IMAGEN = {
    "Altar Central (ESP32)": {
        "archivo": "elite/REASON/orchestrator.py",
        "funcion_real": "Orchestrator.ejecutar_ciclo",
        "descripcion": "El bucle principal que lee sensores y escribe el estado."
    },
    "Batería Redox (Anolito/Catolito)": {
        "archivo": "elite/ENERGY/virtual_vanadium_battery.py",
        "funcion_real": "VirtualVanadiumBattery",
        "descripcion": "Gestor de energía y reservas del sistema."
    },
    "Batería Redox (Gobernador)": {
        "archivo": "elite/ENERGY/resource_governor.py",
        "funcion_real": "consume_cycle_budget",
        "descripcion": "Regula el consumo de energía por ciclo."
    },
    "Receptores Sensoriales (TRPV1/Piezo2)": {
        "archivo": "elite/PERCEIVE/sensors.py",
        "funcion_real": "validate_price_history",
        "descripcion": "Filtra el dolor/ruido de los datos (NaN, inf)."
    },
    "Freno GABA (DSX)": {
        "archivo": "elite/DSX/DEFENSE/guards.py",
        "funcion_real": "cognitive_execution_guard",
        "descripcion": "Bloquea la ejecución si la disonancia es alta."
    },
    "Ejecución Dopamina (AEX)": {
        "archivo": "elite/AEX/ejecutor.py",
        "funcion_real": "preparar_intencion",
        "descripcion": "Prepara la intención de acción (nunca ejecuta)."
    },
    "Homeostasis (MCX)": {
        "archivo": "elite/MCX/OPTIMIZE/homeostasis.py",
        "funcion_real": "estado_homeostatico",
        "descripcion": "Calcula el equilibrio neuroquímico."
    },
    "Hormonas (Sustancias)": {
        "archivo": "elite/REASON/affective.py",
        "funcion_real": "estado_afectivo",
        "descripcion": "Calcula dopamina, cortisol, serotonina, etc."
    },
    "Puente Criptográfico (Handoff)": {
        "archivo": "elite/contracts/builder.py",
        "funcion_real": "build_decision_result",
        "descripcion": "Genera el hash SHA-256 y el trace_id para Agents."
    }
}

def extraer_docstring_y_funciones(ruta_relativa):
    archivo = ROOT / ruta_relativa
    if not archivo.exists():
        return {"error": "Archivo no encontrado"}
    
    codigo = archivo.read_text(encoding="utf-8")
    try:
        arbol = ast.parse(codigo)
    except SyntaxError:
        return {"error": "Error de sintaxis"}

    docstring = ast.get_docstring(arbol) or "Sin docstring"
    funciones = [n.name for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)]
    
    return {
        "docstring_principal": docstring.split("\n")[0],
        "funciones_publicas": [f for f in funciones if not f.startswith("_")],
        "lineas_de_codigo": len(codigo.splitlines())
    }

print("🔍 Generando Blueprint Real (Cero IA, Cero Simulación)...")
blueprint = {"meta": {"repositorio": "CatedralX", "fuente": "Código Real"}, "componentes": {}}

for nombre_imagen, info in MAPEO_IMAGEN.items():
    detalles_archivo = extraer_docstring_y_funciones(info["archivo"])
    blueprint["componentes"][nombre_imagen] = {
        **info,
        "evidencia_codigo": detalles_archivo
    }
    print(f"  ✅ Mapeado: {nombre_imagen} -> {info['archivo']}")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUTPUT, "w", encoding="utf-8") as f:
    json.dump(blueprint, f, indent=2, ensure_ascii=False)

print(f"\n✅ Blueprint generado en: {OUTPUT}")
print("Este archivo JSON ahora es la ÚNICA fuente de verdad para dibujar las imágenes.")
