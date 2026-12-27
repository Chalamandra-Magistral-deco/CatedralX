"""Monitor de recursos y recomendador puro de reequilibrio.

Lee RAM y CPU con psutil y recomienda una acción según el estrés combinado
de los nodos recibidos. No migra carga, no limita CPU y no apaga nodos:
la actuación local, cuando existe, la hace el llamador.
"""

import math

import psutil


def uso_ram_porcentaje() -> float:
    """Return current RAM usage percentage."""
    return float(psutil.virtual_memory().percent)


def uso_cpu_porcentaje() -> float:
    """Return CPU usage percentage measured over a short interval."""
    return float(psutil.cpu_percent(interval=0.1))


def hay_suficiente_recurso(
    umbral_ram: float = 85.0,
    umbral_cpu: float = 90.0,
) -> bool:
    """Return whether RAM and CPU usage remain below their thresholds."""
    ram = uso_ram_porcentaje()
    cpu = uso_cpu_porcentaje()
    return ram < umbral_ram and cpu < umbral_cpu


def memoria_disponible_mb() -> float:
    """Return available memory in mebibytes."""
    return float(psutil.virtual_memory().available / (1024 * 1024))

# ---------------------------------------------------------------------
# ALGORITMO DE REEQUILIBRIO INVERSO (Física de Infraestructura)
# ---------------------------------------------------------------------

def _fraccion(nombre: str, valor: float) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{nombre} debe ser una fracción en [0, 1]")
    numero = float(valor)
    if not math.isfinite(numero) or not 0.0 <= numero <= 1.0:
        raise ValueError(f"{nombre} debe ser una fracción en [0, 1]")
    return numero

class NodoInfraestructura:
    """Nodo con uso de RAM y CPU expresado como fracción en [0, 1]."""

    def __init__(self, nodo_id: str, uso_ram_fraccion: float, uso_cpu_fraccion: float):
        self.nodo_id = nodo_id
        self.uso_ram_fraccion = _fraccion("uso_ram_fraccion", uso_ram_fraccion)
        self.uso_cpu_fraccion = _fraccion("uso_cpu_fraccion", uso_cpu_fraccion)

def calcular_estres_nodo(nodo: NodoInfraestructura) -> float:
    """Estrés combinado S(n): promedio ponderado de fracciones RAM y CPU."""
    return (nodo.uso_ram_fraccion * 0.6) + (nodo.uso_cpu_fraccion * 0.4)

def calcular_reequilibrio(nodos: list[NodoInfraestructura], umbral_estres: float = 0.85) -> dict:
    """
    Algoritmo de reequilibrio orientado a la minimización del riesgo global.
    """
    # 1. Monitoreo Continuo: Encontrar nodo saturado
    nodos_saturados = [n for n in nodos if calcular_estres_nodo(n) > umbral_estres]
    if not nodos_saturados:
        return {"accion": "NINGUNA", "razon": "Todos los nodos operan por debajo del umbral."}

    nodo_origen = max(nodos_saturados, key=calcular_estres_nodo)
    
    # 2. Cálculo de Nodo Saturado y Delta Inverso
    estres_origen = calcular_estres_nodo(nodo_origen)
    delta_inverso = estres_origen - umbral_estres
    
    # 3. Matriz de Afinidad y Costo Total
    candidatos = [n for n in nodos if n.nodo_id != nodo_origen.nodo_id]
    if not candidatos:
        return {"accion": "THROTTLING", "razon": "No hay nodos candidatos para migrar."}

    # 4. Migración Dirigida (Minimizar Costo Global)
    # En un sistema real, TransferCost y AffinityPenalty vendrían de la red.
    # Aquí simulamos que el costo es mayor si el nodo destino ya está muy ocupado.
    mejor_candidato = None
    menor_costo = float('inf')

    for candidato in candidatos:
        # Cost(i,j) = TransferCost + AffinityPenalty
        # Si el candidato tiene mucho estrés, la penalización es alta.
        affinity_penalty = calcular_estres_nodo(candidato) * 2.0
        transfer_cost = 1.0  # Costo base de mover datos
        costo_total = transfer_cost + affinity_penalty
        
        if costo_total < menor_costo:
            menor_costo = costo_total
            mejor_candidato = candidato

    if mejor_candidato and menor_costo < 2.5: # Umbral de fallback
        # 5. Consolidación Inversa
        estres_final_origen = estres_origen - delta_inverso
        apagar_origen = estres_final_origen < 0.10

        return {
            "accion": "MIGRAR",
            "nodo_origen": nodo_origen.nodo_id,
            "nodo_destino": mejor_candidato.nodo_id,
            "delta_inverso": round(delta_inverso, 4),
            "costo_total": round(menor_costo, 4),
            "apagar_origen": apagar_origen
        }
    else:
        # 6. Estrategia de Fallback (Throttling Local)
        return {
            "accion": "THROTTLING",
            "razon": "Ningún nodo candidato satisface la migración sin exceder el costo.",
            "nodo_afectado": nodo_origen.nodo_id
        }
