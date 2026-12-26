"""Homeostasis Metabólica (modelo biomimético VRFB).

Implementa cálculos de potencial y umbrales de seguridad. El estado actual
no calcula energía almacenada ni capacidad electroquímica disponible: esa
medición requiere parámetros y balances que todavía no están modelados.
"""
from __future__ import annotations
import math
from typing import Any
import numpy as np

def _bounded(value: Any, name: str, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} debe ser numérico") from exc
    if not np.isfinite(number):
        raise ValueError(f"{name} debe ser finito")
    return float(np.clip(number, 0.0, 1.0))

# ---------------------------------------------------------------------
# Capa 1 — Seguridad básica
# ---------------------------------------------------------------------
def umbrales_seguridad(neuro: dict[str, float], panic: bool = False) -> dict[str, Any]:
    cortisol = _bounded(neuro.get("cortisol_C", neuro.get("cortisol", 1.0)), "cortisol", 1.0)
    dopamina = _bounded(neuro.get("dopamina_D", neuro.get("dopamina", 0.0)), "dopamina", 0.0)
    defensivo = bool(panic) or cortisol >= 0.7
    return {
        "modo_base": "DEFENSIVO" if defensivo else "NORMAL",
        "agresividad_base": 0.0 if defensivo else round(dopamina * (1.0 - cortisol), 4),
        "umbral_minimo": 1.0 if defensivo else round(0.4 + cortisol * 0.4, 4),
        "operaciones_permitidas": not defensivo,
        "orders_allowed": False,
    }

def parametros_homeostaticos(neuro: dict[str, float], panic: bool = False) -> dict[str, Any]:
    base = umbrales_seguridad(neuro, panic)
    return {
        "modo": base["modo_base"],
        "agresividad": base["agresividad_base"],
        "umbral_minimo": base["umbral_minimo"],
        "orders_allowed": False,
    }

# ---------------------------------------------------------------------
# Capa 2 — Fórmulas Biofísicas (Nernst y GHK)
# ---------------------------------------------------------------------

def calcular_nernst(dopamina: float, cortisol: float, temperatura_c: float = 25.0) -> float:
    """
    Ecuación de Nernst (VRFB): E = E0 - (RT/nF) * ln([Reducido]/[Oxidado])
    Dopamina = Especies Oxidadas (Acción).
    Cortisol = Especies Reducidas (Reposo).
    """
    d = max(1e-9, _bounded(dopamina, "dopamina", 0.5))
    c = max(1e-9, _bounded(cortisol, "cortisol", 0.3))
    
    E0 = 1.26 # Potencial estándar VRFB
    R = 8.314 # J/(mol K)
    F = 96485.0 # C/mol
    n = 1.0 # Número de electrones
    T = temperatura_c + 273.15

    # Aplicamos la fórmula de la imagen
    E = E0 - ((R * T) / (n * F)) * math.log(c / d)
    return float(np.clip(E, 0.0, 2.0)) # El potencial no pasa de 2V en VRFB

def calcular_ghk(potasio_out, sodio_out, potasio_in, sodio_in, temperatura_c=25.0) -> float:
    """
    Ecuación Goldman-Hodgkin-Katz (Potencial de Membrana).
    Asumimos permeabilidades relativas estándar (P_K=1.0, P_Na=0.04).
    """
    P_K = 1.0
    P_Na = 0.04
    R = 8.314
    F = 96485.0
    T = temperatura_c + 273.15

    numerador = (P_K * max(1e-9, potasio_out)) + (P_Na * max(1e-9, sodio_out))
    denominador = (P_K * max(1e-9, potasio_in)) + (P_Na * max(1e-9, sodio_in))

    Vm = ((R * T) / F) * math.log(numerador / denominador)
    return float(Vm)

def calcular_beta(dopamina, cortisol, serotonina, volatilidad, gap_norm) -> float:
    """Mantiene la firma original, pero usa el Nernst para el potencial de celda."""
    nernst_E = calcular_nernst(dopamina, cortisol)
    # Modulamos el potencial por el riesgo (volatilidad y gap)
    riesgo = (volatilidad / 100.0) + (abs(gap_norm) / 50.0)
    beta = nernst_E * (1.0 / (1.0 + riesgo)) * (0.5 + _bounded(serotonina, "s", 0.5) * 0.5)
    return float(np.clip(beta, 0.1, 5.0))

# ---------------------------------------------------------------------
# Capa 3 — Aprendizaje y decisión
# ---------------------------------------------------------------------
def softmax(q_values: list[float], beta: float) -> list[float]:
    q = np.asarray(q_values, dtype=float)
    if q.size == 0: return []
    if not np.all(np.isfinite(q)): raise ValueError("q_values debe ser finito")
    temperature = float(beta)
    if not np.isfinite(temperature) or temperature <= 0.0: raise ValueError("beta > 0")
    shifted = q - np.max(q)
    exponentials = np.exp(temperature * shifted)
    probabilities = exponentials / np.sum(exponentials)
    return probabilities.tolist()

def q_learning_actualizar(q_actual: float, recompensa: float, max_q_futuro: float, alpha: float = 0.1, gamma: float = 0.95) -> float:
    values = np.asarray([q_actual, recompensa, max_q_futuro, alpha, gamma], dtype=float)
    if not np.all(np.isfinite(values)): raise ValueError("Q-learning finito")
    if not 0.0 <= alpha <= 1.0 or not 0.0 <= gamma <= 1.0: raise ValueError("alpha/gamma inválido")
    nuevo_q = q_actual + alpha * (recompensa + gamma * max_q_futuro - q_actual)
    return float(np.clip(nuevo_q, -1.0, 1.0))

def tamaño_posicion_optimo(rendimientos: list[float], perdida_max_aceptada: float = 0.1) -> float:
    if not rendimientos: return 0.0
    perdida = float(perdida_max_aceptada)
    if not np.isfinite(perdida) or perdida <= 0.0: raise ValueError("perdida debe ser > 0")
    returns = np.asarray(rendimientos, dtype=float)
    if returns.ndim != 1 or not np.all(np.isfinite(returns)): raise ValueError("returns 1D finito")
    mejor_fraccion = 0.0
    mejor_crecimiento = 0.0
    for fraccion in np.linspace(0.01, 0.5, 20):
        factores = 1.0 + fraccion * returns / perdida
        if np.any(factores <= 0.0): continue
        crecimiento = float(np.sum(np.log(factores)))
        if crecimiento > mejor_crecimiento:
            mejor_crecimiento = crecimiento
            mejor_fraccion = float(fraccion)
    return round(mejor_fraccion, 4)

# ---------------------------------------------------------------------
# Capa 4 — Control homeostático y Estado Unificado
# ---------------------------------------------------------------------
def homeostasis_lqr(estado: np.ndarray, q_matrix: np.ndarray | float, r_matrix: np.ndarray | float) -> tuple[float, float]:
    state = np.asarray(estado, dtype=float)
    q_value = np.asarray(q_matrix, dtype=float)
    r_value = np.asarray(r_matrix, dtype=float)
    if state.size == 0 or not np.all(np.isfinite(state)): raise ValueError("estado finito")
    if q_value.size != 1 or r_value.size != 1: raise ValueError("Q y R escalares")
    q = float(q_value.reshape(-1)[0])
    r = float(r_value.reshape(-1)[0])
    if not np.isfinite(q) or not np.isfinite(r) or q < 0.0 or r < 0.0: raise ValueError("Q y R finitos >= 0")
    if q + r == 0.0: raise ValueError("Q+R != 0")
    ganancia = q / (q + r)
    señal_control = -ganancia * float(state.reshape(-1)[0])
    return float(ganancia), float(señal_control)

def estado_homeostatico(hormonas: dict[str, float], mercado: dict[str, float], panic: bool = False) -> dict[str, Any]:
    base = umbrales_seguridad(hormonas, panic)
    if base["modo_base"] == "DEFENSIVO":
        beta, modo, sensibilidad = 0.1, "DEFENSIVO", 0.9091
    else:
        beta = calcular_beta(
            hormonas.get("dopamina_D", 0.5),
            hormonas.get("cortisol_C", 0.3),
            hormonas.get("serotonina_S", 0.5),
            mercado.get("volatilidad", 0.01),
            mercado.get("gap", 0.0),
        )
        modo = "AGRESIVO" if beta > 1.5 else "CONSERVADOR" if beta < 0.5 else "EQUILIBRADO"
        sensibilidad = round(1.0 / (1.0 + beta), 4)
    
    # Calculamos GHK (Potencial de membrana global)
    ghk_vm = calcular_ghk(
        potasio_out=hormonas.get("potasio_out", 5.0),
        sodio_out=hormonas.get("sodio_out", 140.0),
        potasio_in=hormonas.get("potasio_in", 140.0),
        sodio_in=hormonas.get("sodio_in", 10.0)
    )

    return {
        **base,
        "modo": base["modo_base"],
        "agresividad": base["agresividad_base"],
        "beta_precision": round(beta, 4),
        "ghk_membrana_mV": round(ghk_vm * 1000, 2), # En mV
        "modo_operativo": modo,
        "sensibilidad": sensibilidad,
        "orders_allowed": False,
    }

def setpoint() -> dict[str, float]:
    return {"cortisol": 0.3, "dopamina": 0.6, "serotonina": 0.7, "riesgo": 0.25}

def desvio(actual: dict[str, float], objetivo: dict[str, float] | None = None) -> dict[str, float]:
    t = objetivo or setpoint()
    return {k: round(actual.get(k, 0.0) - t[k], 6) for k in t}

class BateriaVanadioReal:
    """Corazón Biomimético Dual (VRFB) de OPTIMIZE.

    Anolito (V2+/V3+): polo de Potencia y Acción (dopamina).
    Catolito (V4+/V5+): polo de Reserva y Reposo (cortisol/GABA).
    Corazón dual: circulación sincronizada; rama menor limita flujo.
    """
    def __init__(self, tank_hal=None):
        self.ciclos = 0
        self.anolito = {"V2": 0.5, "V3": 0.5}       # V2 reducido, V3 oxidado
        self.catolito = {"VO2": 0.5, "VO2_plus": 0.5}  # VO2=V4+ reducido, VO2_plus=V5+ oxidado
        self.serotonina = 0.5
        self.volatilidad = 0.0
        self.gap = 0.0
        self.potencial_celda = calcular_nernst(self.anolito["V3"], self.catolito["VO2_plus"])
        self.perdida = 0.25
        self.tank_hal = tank_hal
        self.tanques = None

    def inyectar_electrolitos(self, dopamina, cortisol, serotonina, volatilidad, gap):
        self.ciclos += 1
        dop = _bounded(dopamina, "dopamina", 0.5)
        cort = _bounded(cortisol, "cortisol", 0.3)
        # Anolito: dopamina -> oxidación (acción/potencia)
        self.anolito["V3"] = dop
        self.anolito["V2"] = 1.0 - dop
        # Catolito: cortisol -> reducción (reserva/reposo)
        self.catolito["VO2"] = cort
        self.catolito["VO2_plus"] = 1.0 - cort
        
        self.serotonina = _bounded(serotonina, "serotonina", 0.5)
        self.volatilidad = float(volatilidad)
        self.gap = float(gap)
        if self.volatilidad != self.volatilidad or abs(self.volatilidad) == float("inf"):
            raise ValueError("volatilidad no finita")
        if self.gap != self.gap or abs(self.gap) == float("inf"):
            raise ValueError("gap no finito")
        self.potencial_celda = calcular_nernst(self.anolito["V3"], self.catolito["VO2_plus"])
        self.perdida = round(0.25 * (0.5 ** (self.ciclos / 96)), 6)
        if self.tank_hal is not None:
            self.tanques = self.tank_hal.read().to_dict()

    def estado_bateria(self):
        modo = estado_homeostatico(
            {
                "dopamina_D": self.anolito["V3"],
                "cortisol_C": self.catolito["VO2"],   # reducido = cortisol real (V4+)
                "serotonina_S": self.serotonina,
            },
            {"volatilidad": self.volatilidad, "gap": self.gap}
        )
        return {
            "anolito": self.anolito,
            "catolito": self.catolito,
            "potencial_celda": round(self.potencial_celda, 4),
            "perdida_autodescarga": self.perdida,
            "modo": modo["modo_operativo"],
            "modo_base": modo["modo_base"],
            "beta_precision": modo["beta_precision"],
            "sensibilidad": modo["sensibilidad"],
            "ghk_membrana_mV": modo["ghk_membrana_mV"],
            "agresividad_base": modo["agresividad_base"],
            "umbral_minimo": modo["umbral_minimo"],
            # Permiso homeostático/de seguridad; no representa energía medida.
            "seguridad_operativa_ok": modo["operaciones_permitidas"],
            "energia_modelada": False,
            "energia_disponible": None,
            # Alias heredado: se conserva por compatibilidad con el orquestador.
            # Su valor refleja la compuerta de seguridad, no el SOC ni la reserva.
            "energia_ok": modo["operaciones_permitidas"],
            "ejecucion": modo["operaciones_permitidas"],
            "orders_allowed": modo["orders_allowed"],
            "corazon": {
                "anolito_rol": "Potencia/Accion",
                "catolito_rol": "Reserva/Reposo",
                "V2_reducido": self.anolito["V2"],
                "V3_oxidado": self.anolito["V3"],
                "V4_reducido_VO2": self.catolito["VO2"],
                "V5_oxidado_VO2_plus": self.catolito["VO2_plus"],
                "flujo_efectivo_mL_min": (self.tanques or {}).get("flow_effective_mL_min"),
                "equilibrio_agua_drift_mL": (self.tanques or {}).get("water_balance_drift_mL"),
            },
            "tanques": self.tanques,
        }
