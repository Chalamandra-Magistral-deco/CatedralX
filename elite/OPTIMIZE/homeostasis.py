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
    if isinstance(default, bool):
        raise ValueError(f"{name} default debe ser finito")
    try:
        fallback = float(default)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} default debe ser finito") from exc
    if not np.isfinite(fallback):
        raise ValueError(f"{name} default debe ser finito")
    if isinstance(value, bool):
        return float(np.clip(fallback, 0.0, 1.0))
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return float(np.clip(fallback, 0.0, 1.0))
    if not np.isfinite(number):
        return float(np.clip(fallback, 0.0, 1.0))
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

def _concentracion_ionica_mM(valor, nombre, actual):
    """Valida una concentración iónica en mM; None conserva el estado."""
    if valor is None:
        return actual
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser una concentración positiva y finita en mM")
    concentracion = float(valor)
    if concentracion != concentracion or abs(concentracion) == float("inf") or concentracion <= 0:
        raise ValueError(f"{nombre} debe ser una concentración positiva y finita en mM")
    return concentracion

class BateriaVanadioReal:
    # VRFB con inventarios molares. Corriente positiva carga, negativa descarga.
    # Las hormonas son observaciones de control; no escriben especies.
    # Propiedad arquitectonica: Catolito (+) vive en Agents/task_contracts.py,
    # la celda de transformacion vive en REASON y Anolito (-) vive en OPTIMIZE.
    # Esta clase modela la celda; no es propietaria de ambos depositos.
    FARADAY_C_MOL = 96485.0

    def __init__(self, tank_hal=None, *, reloj=None, volumen_anolito_L=1.0,
                 volumen_catolito_L=1.0, concentracion_vanadio_M=1.0,
                 soc_inicial=0.5, concentracion_protones_M=2.0,
                 concentracion_protones_min_M=0.1,
                 concentracion_protones_max_M=6.0, temperatura_c=25.0,
                 resistencia_interna_ohm=0.01, corriente_max_A=10.0,
                 soc_min=0.05, soc_max=0.95):
        self.volumen_anolito_L = _finito(volumen_anolito_L, "volumen_anolito_L")
        self.volumen_catolito_L = _finito(volumen_catolito_L, "volumen_catolito_L")
        self.concentracion_vanadio_M = _finito(concentracion_vanadio_M, "concentracion_vanadio_M")
        self.soc_min = _finito(soc_min, "soc_min")
        self.soc_max = _finito(soc_max, "soc_max")
        soc = _finito(soc_inicial, "soc_inicial")
        protones_M = _finito(concentracion_protones_M, "concentracion_protones_M")
        self.protones_min_M = _finito(concentracion_protones_min_M, "concentracion_protones_min_M")
        self.protones_max_M = _finito(concentracion_protones_max_M, "concentracion_protones_max_M")
        self.temperatura_c = _finito(temperatura_c, "temperatura_c")
        self.resistencia_interna_ohm = _finito(resistencia_interna_ohm, "resistencia_interna_ohm")
        self.corriente_max_A = _finito(corriente_max_A, "corriente_max_A")
        if min(self.volumen_anolito_L, self.volumen_catolito_L,
               self.concentracion_vanadio_M) <= 0.0:
            raise ValueError("volúmenes y concentración de vanadio deben ser positivos")
        if not 0.0 <= self.soc_min < self.soc_max <= 1.0:
            raise ValueError("soc_min/soc_max inválidos")
        if not self.soc_min <= soc <= self.soc_max:
            raise ValueError("soc_inicial fuera de [soc_min, soc_max]")
        if not 0.0 < self.protones_min_M <= protones_M <= self.protones_max_M:
            raise ValueError("concentración de protones fuera de rango")
        if (self.temperatura_c <= -273.15 or self.resistencia_interna_ohm < 0.0
                or self.corriente_max_A <= 0.0):
            raise ValueError("temperatura, resistencia o corriente máxima inválidas")
        total_neg = self.volumen_anolito_L * self.concentracion_vanadio_M
        total_pos = self.volumen_catolito_L * self.concentracion_vanadio_M
        self.inventarios_mol = {
            "V2": soc * total_neg,
            "V3": (1.0 - soc) * total_neg,
            "VO2": (1.0 - soc) * total_pos,
            "VO2_plus": soc * total_pos,
        }
        self.protones_mol = {
            "anolito": protones_M * self.volumen_anolito_L,
            "catolito": protones_M * self.volumen_catolito_L,
        }
        self.ciclos = 0
        self.dopamina = 0.5
        self.cortisol = 0.3
        self.serotonina = 0.5
        self.volatilidad = 0.0
        self.gap = 0.0
        self.iones_mM = {"potasio_out": 5.0, "sodio_out": 140.0,
                         "potasio_in": 140.0, "sodio_in": 10.0}
        self.carga_neta_C = 0.0
        self.energia_neta_J = 0.0
        self.tiempo_operacion_s = 0.0
        self.ultimo_paso = None
        self.transacciones = {}
        self._fault_flag = False
        # H60: replay transacciones desde JSONL para idempotencia cross-restart
        self._replay_transacciones_from_jsonl()
        self.perdida = 0.0
        self.tank_hal = tank_hal
        if reloj is not None and not callable(reloj):
            raise ValueError("reloj debe ser callable")
        if reloj is None:
            import time
            reloj = time.monotonic
        self._reloj = reloj
        self._reloj_inicio = None
        self._timestamp_hal_inicio = None
        self.tanques = None
        self.anolito = {}
        self.catolito = {}
        self._sincronizar_fracciones()
        self.potencial_celda = self._ocv()
        self.voltaje_terminal = self.potencial_celda
        if self.tank_hal is not None:
            self.comandar_tanques()

    def _totales_mol(self):
        return (self.inventarios_mol["V2"] + self.inventarios_mol["V3"],
                self.inventarios_mol["VO2"] + self.inventarios_mol["VO2_plus"])

    def _soc(self):
        total_neg, total_pos = self._totales_mol()
        return (self.inventarios_mol["V2"] / total_neg,
                self.inventarios_mol["VO2_plus"] / total_pos)

    def _sincronizar_fracciones(self):
        total_neg, total_pos = self._totales_mol()
        self.anolito = {"V2": self.inventarios_mol["V2"] / total_neg,
                        "V3": self.inventarios_mol["V3"] / total_neg}
        self.catolito = {"VO2": self.inventarios_mol["VO2"] / total_pos,
                         "VO2_plus": self.inventarios_mol["VO2_plus"] / total_pos}

    def _concentraciones_M(self):
        return {
            "V2": self.inventarios_mol["V2"] / self.volumen_anolito_L,
            "V3": self.inventarios_mol["V3"] / self.volumen_anolito_L,
            "VO2": self.inventarios_mol["VO2"] / self.volumen_catolito_L,
            "VO2_plus": self.inventarios_mol["VO2_plus"] / self.volumen_catolito_L,
            "H_anolito": self.protones_mol["anolito"] / self.volumen_anolito_L,
            "H_catolito": self.protones_mol["catolito"] / self.volumen_catolito_L,
        }

    def _ocv(self):
        c = self._concentraciones_M()
        return calcular_ocv_vrfb(c["V2"], c["V3"], c["VO2"], c["VO2_plus"],
                                 c["H_catolito"], self.temperatura_c)

    def _timestamp_para_comando(self):
        ahora = _finito(self._reloj(), "reloj")
        if self._reloj_inicio is None:
            base = _finito(self.tank_hal.read().timestamp, "tank_hal.timestamp")
            if base < 0.0:
                raise ValueError("tank_hal.timestamp no puede ser negativo")
            self._reloj_inicio = ahora
            self._timestamp_hal_inicio = base
            return base
        transcurrido = ahora - self._reloj_inicio
        if transcurrido < 0.0:
            raise ValueError("reloj no monotónico")
        return self._timestamp_hal_inicio + transcurrido

    def comandar_tanques(self, pwm_anolito=0.0, pwm_catolito=0.0, *,
                         ruta=None, contactor="OFF", emergency_isolate=False):
        """Única puerta productiva hacia TankCommand/apply."""
        if self.tank_hal is None:
            raise RuntimeError("tank_hal no inyectado")
        if ruta not in (None, "PERCEIVE", "OUTPUT"):
            raise ValueError("ruta debe ser None, PERCEIVE u OUTPUT")
        if not isinstance(emergency_isolate, bool):
            raise ValueError("emergency_isolate debe ser bool")
        if emergency_isolate:
            pwm_anolito = pwm_catolito = 0.0
            ruta = None
            contactor = "OFF"
        from OPTIMIZE.vrfb_tank_hal import TankCommand
        campos = {
            "pump_pwm_anolito": pwm_anolito,
            "pump_pwm_catolito": pwm_catolito,
            "perceive_open": ruta == "PERCEIVE",
            "output_open": ruta == "OUTPUT",
            "contactor": contactor,
            "emergency_isolate": emergency_isolate,
        }
        TankCommand(timestamp=0.0, **campos).validate()
        cmd = TankCommand(timestamp=self._timestamp_para_comando(), **campos)
        self.tank_hal.apply(cmd)
        self.tanques = self.tank_hal.read().to_dict()
        return dict(self.tanques)

    def detener_tanques(self):
        return self.comandar_tanques(emergency_isolate=True)

    def _replay_transacciones_from_jsonl(self):
        """H60: reconstruye self.transacciones desde el JSONL persistido."""
        import json as _json
        try:
            path = self._event_path()
            if not path.exists():
                return
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ev = _json.loads(line)
                    except Exception:
                        continue
                    txid = ev.get("transaction_id")
                    if not txid:
                        continue
                    if txid in self.transacciones:
                        continue
                    huella = (
                        "replay",
                        float(ev.get("current_A", 0.0)),
                        float(ev.get("dt_s", 0.0)),
                    )
                    self.transacciones[txid] = (huella, ev)
        except Exception:
            pass

    def _recibo_si_duplicada(self, transaction_id, huella):
        if transaction_id is None or transaction_id not in self.transacciones:
            return None
        huella_previa, recibo_previo = self.transacciones[transaction_id]
        replay_compatible = (
            isinstance(huella_previa, tuple)
            and len(huella_previa) == 3
            and huella_previa[0] == "replay"
            and isinstance(huella, tuple)
            and len(huella) >= 3
            and huella[1] == huella_previa[1]
            and huella[2] == huella_previa[2]
        )
        if huella_previa != huella and not replay_compatible:
            raise ValueError("transaction_id duplicado con parámetros distintos")
        recibo = dict(recibo_previo)
        recibo["duplicada"] = True
        return recibo

    @staticmethod
    def _event_path():
        import os
        from pathlib import Path as _P
        configured = os.getenv('CATEDRALX_VRFB_EVENT_PATH')
        if configured:
            return _P(configured).expanduser().resolve()
        try:
            from OPTIMIZE.state_paths import canonical_state_path
            return canonical_state_path().with_suffix('.vrfb_events.jsonl')
        except Exception:
            return _P.home() / '.local' / 'state' / 'chalamandra' / 'catedralx' / 'vrfb_events.jsonl'

    def _persist_vrfb_event(self, paso_dict, old_h, new_h):
        import os, json, uuid, time, fcntl
        try:
            path = self._event_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            lock = path.with_name(path.name + '.lock')
            delta = {}
            if 'moles_electrones' in paso_dict:
                xi = float(paso_dict['moles_electrones'])
                delta = {'V2': +xi, 'V3': -xi, 'V4': -xi, 'V5': +xi}
            event = {
                'event_id': uuid.uuid4().hex,
                'timestamp': time.time(),
                'source': 'CALCULATED',
                'current_A': float(paso_dict.get('corriente_aplicada_A', 0.0)),
                'dt_s': float(paso_dict.get('dt_s', 0.0)),
                'delta_moles': delta,
                'energy_delta_J': float(paso_dict.get('energia_absorbida_J', 0.0)),
                'previous_state_hash': old_h,
                'new_state_hash': new_h,
                'validation_status': 'ok' if not paso_dict.get('limitada_por') else 'clamped',
                'limitada_por': list(paso_dict.get('limitada_por', [])),
                'transaction_id': paso_dict.get('transaction_id'),
            }
            line = json.dumps(event, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
            fd = os.open(str(lock), os.O_CREAT | os.O_RDWR, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                with path.open('a', encoding='utf-8') as f:
                    f.write(line + '\n'); f.flush(); os.fsync(f.fileno())
            finally:
                try: fcntl.flock(fd, fcntl.LOCK_UN)
                finally: os.close(fd)
            return True
        except Exception:
            return False

    @staticmethod
    def _state_hash(moles_dict):
        import json, hashlib
        payload = json.dumps(moles_dict, sort_keys=True, separators=(',', ':'), allow_nan=False)
        return hashlib.sha256(payload.encode('utf-8')).hexdigest()

    def paso_electroquimico(self, corriente_A, dt_s, *,
                            flujo_anolito_mL_min=None, flujo_catolito_mL_min=None,
                            utilizacion_max_flujo=1.0, transaction_id=None,
                            huella_transaccion=None):
        corriente_solicitada = _finito(corriente_A, "corriente_A")
        dt = _finito(dt_s, "dt_s")
        utilizacion = _finito(utilizacion_max_flujo, "utilizacion_max_flujo")
        if dt < 0.0:
            raise ValueError("dt_s no puede ser negativo")
        if not 0.0 < utilizacion <= 1.0:
            raise ValueError("utilizacion_max_flujo debe estar en (0, 1]")
        if (flujo_anolito_mL_min is None) != (flujo_catolito_mL_min is None):
            raise ValueError("deben suministrarse ambos flujos o ninguno")
        flujo_neg = flujo_pos = None
        if flujo_anolito_mL_min is not None:
            flujo_neg = _finito(flujo_anolito_mL_min, "flujo_anolito_mL_min")
            flujo_pos = _finito(flujo_catolito_mL_min, "flujo_catolito_mL_min")
            if flujo_neg < 0.0 or flujo_pos < 0.0:
                raise ValueError("los flujos no pueden ser negativos")
        huella = (
            huella_transaccion
            if huella_transaccion is not None
            else ("paso", corriente_solicitada, dt, flujo_neg, flujo_pos, utilizacion)
        )
        recibo_duplicado = self._recibo_si_duplicada(transaction_id, huella)
        if recibo_duplicado is not None:
            return recibo_duplicado
        limitada_por = []
        corriente_limitada = max(-self.corriente_max_A,
                                 min(self.corriente_max_A, corriente_solicitada))
        if corriente_limitada != corriente_solicitada:
            limitada_por.append("corriente_max")
        xi_solicitado = corriente_limitada * dt / self.FARADAY_C_MOL
        total_neg, total_pos = self._totales_mol()
        n = self.inventarios_mol
        limites_sup = {
            "reactivos": min(n["V3"], n["VO2"]),
            "soc_max": min(self.soc_max * total_neg - n["V2"],
                           self.soc_max * total_pos - n["VO2_plus"]),
            "protones_max": min(
                self.protones_max_M * self.volumen_catolito_L - self.protones_mol["catolito"],
                self.protones_max_M * self.volumen_anolito_L - self.protones_mol["anolito"]),
        }
        limites_inf = {
            "reactivos": -min(n["V2"], n["VO2_plus"]),
            "soc_min": -min(n["V2"] - self.soc_min * total_neg,
                            n["VO2_plus"] - self.soc_min * total_pos),
            "protones_min": -min(
                self.protones_mol["catolito"] - self.protones_min_M * self.volumen_catolito_L,
                self.protones_mol["anolito"] - self.protones_min_M * self.volumen_anolito_L),
        }
        if flujo_neg is not None and xi_solicitado != 0.0:
            c = self._concentraciones_M()
            if xi_solicitado > 0.0:
                tasa = min(flujo_neg / 60000.0 * c["V3"],
                           flujo_pos / 60000.0 * c["VO2"]) * utilizacion
                limites_sup["flujo"] = tasa * dt
            else:
                tasa = min(flujo_neg / 60000.0 * c["V2"],
                           flujo_pos / 60000.0 * c["VO2_plus"]) * utilizacion
                limites_inf["flujo"] = -tasa * dt
        xi_max = max(0.0, min(limites_sup.values()))
        xi_min = min(0.0, max(limites_inf.values()))
        if xi_solicitado > xi_max:
            limitada_por.append(min(limites_sup, key=limites_sup.get))
        if xi_solicitado < xi_min:
            limitada_por.append(max(limites_inf, key=limites_inf.get))
        xi = min(max(xi_solicitado, xi_min), xi_max)
        ocv_antes = self._ocv()
        n["V2"] += xi
        n["V3"] -= xi
        n["VO2"] -= xi
        n["VO2_plus"] += xi
        self.protones_mol["catolito"] += xi
        self.protones_mol["anolito"] += xi
        self._sincronizar_fracciones()
        ocv_despues = self._ocv()
        corriente_aplicada = xi * self.FARADAY_C_MOL / dt if dt > 0.0 else 0.0
        voltaje_terminal = ((ocv_antes + ocv_despues) / 2.0
                            + corriente_aplicada * self.resistencia_interna_ohm)
        carga_C = xi * self.FARADAY_C_MOL
        energia_J = voltaje_terminal * carga_C
        self.carga_neta_C += carga_C
        self.energia_neta_J += energia_J
        self.tiempo_operacion_s += dt
        self.potencial_celda = ocv_despues
        self.voltaje_terminal = voltaje_terminal
        soc_neg, soc_pos = self._soc()
        total_neg_despues, total_pos_despues = self._totales_mol()
        self.ultimo_paso = {
            "transaction_id": transaction_id,
            "duplicada": False,
            "corriente_solicitada_A": corriente_solicitada,
            "corriente_aplicada_A": corriente_aplicada,
            "dt_s": dt,
            "carga_C": carga_C,
            "moles_electrones": xi,
            "limitada_por": limitada_por,
            "voltaje_ocv_antes_V": ocv_antes,
            "voltaje_ocv_despues_V": ocv_despues,
            "voltaje_terminal_V": voltaje_terminal,
            "potencia_absorbida_W": voltaje_terminal * corriente_aplicada,
            "energia_absorbida_J": energia_J,
            "protones_reaccion_catolito_mol": 2.0 * xi,
            "protones_membrana_catolito_a_anolito_mol": xi,
            "soc_anolito": soc_neg,
            "soc_catolito": soc_pos,
            "flujo_anolito_mL_min": flujo_neg,
            "flujo_catolito_mL_min": flujo_pos,
            "utilizacion_max_flujo": utilizacion,
            "residuo_conservacion_anolito_mol": total_neg_despues - total_neg,
            "residuo_conservacion_catolito_mol": total_pos_despues - total_pos,
        }
        if transaction_id is not None:
            self.transacciones[transaction_id] = (huella, dict(self.ultimo_paso))
        residuo_v = max(
            abs(self.ultimo_paso['residuo_conservacion_anolito_mol']),
            abs(self.ultimo_paso['residuo_conservacion_catolito_mol']),
        )
        self._fault_flag = residuo_v > 1e-9
        _old_h = self._state_hash({'V2': n['V2'] - xi, 'V3': n['V3'] + xi, 'V4': n['VO2'] + xi, 'V5': n['VO2_plus'] - xi})
        _new_h = self._state_hash({'V2': n['V2'], 'V3': n['V3'], 'V4': n['VO2'], 'V5': n['VO2_plus']})
        self.ultimo_paso['previous_state_hash'] = _old_h
        self.ultimo_paso['new_state_hash'] = _new_h
        self._persist_vrfb_event(self.ultimo_paso, _old_h, _new_h)
        return dict(self.ultimo_paso)

    def _comandar_para_corriente(self, corriente_A, dt_s,
                                 flujo_anolito_mL_min,
                                 flujo_catolito_mL_min,
                                 utilizacion_max_flujo):
        corriente = _finito(corriente_A, "corriente_A")
        dt = _finito(dt_s, "dt_s")
        utilizacion = _finito(utilizacion_max_flujo, "utilizacion_max_flujo")
        if dt < 0.0:
            raise ValueError("dt_s no puede ser negativo")
        if not 0.0 < utilizacion <= 1.0:
            raise ValueError("utilizacion_max_flujo debe estar en (0, 1]")
        if (flujo_anolito_mL_min is None) != (flujo_catolito_mL_min is None):
            raise ValueError("deben suministrarse ambos flujos o ninguno")

        q_anolito = q_catolito = None
        if flujo_anolito_mL_min is not None:
            q_anolito = _finito(flujo_anolito_mL_min, "flujo_anolito_mL_min")
            q_catolito = _finito(flujo_catolito_mL_min, "flujo_catolito_mL_min")
            if q_anolito < 0.0 or q_catolito < 0.0:
                raise ValueError("los flujos no pueden ser negativos")

        if corriente == 0.0 or dt == 0.0:
            self.comandar_tanques()
            return 0.0, 0.0

        contactor = "CHARGE" if corriente > 0.0 else "DISCHARGE"
        ruta = "PERCEIVE" if corriente > 0.0 else "OUTPUT"

        if q_anolito is None:
            concentraciones = self._concentraciones_M()
            if corriente > 0.0:
                c_anolito = concentraciones["V3"]
                c_catolito = concentraciones["VO2"]
            else:
                c_anolito = concentraciones["V2"]
                c_catolito = concentraciones["VO2_plus"]
            if min(c_anolito, c_catolito) <= 0.0:
                self.comandar_tanques()
                return 0.0, 0.0
            q_anolito = (
                60000.0 * abs(corriente)
                / (self.FARADAY_C_MOL * c_anolito * utilizacion)
            )
            q_catolito = (
                60000.0 * abs(corriente)
                / (self.FARADAY_C_MOL * c_catolito * utilizacion)
            )

        try:
            q_max = _finito(
                self.tank_hal.read().to_dict().get("q_max_bomba_mL_min"),
                "q_max_bomba_mL_min",
            )
        except (TypeError, ValueError, OverflowError):
            self.comandar_tanques()
            return 0.0, 0.0
        if q_max <= 0.0:
            self.comandar_tanques()
            return 0.0, 0.0

        telemetria = self.comandar_tanques(
            min(100.0, 100.0 * q_anolito / q_max),
            min(100.0, 100.0 * q_catolito / q_max),
            ruta=ruta,
            contactor=contactor,
        )
        return (
            float(telemetria["flow_anolito_mL_min"]),
            float(telemetria["flow_catolito_mL_min"]),
        )

    def inyectar_electrolitos(self, dopamina, cortisol, serotonina,
                              volatilidad, gap, *, potasio_out=None,
                              sodio_out=None, potasio_in=None, sodio_in=None,
                              corriente_A=None, dt_s=0.0,
                              flujo_anolito_mL_min=None,
                              flujo_catolito_mL_min=None,
                              utilizacion_max_flujo=1.0, transaction_id=None):
        try:
            return self._inyectar_electrolitos_impl(
                dopamina, cortisol, serotonina, volatilidad, gap,
                potasio_out=potasio_out, sodio_out=sodio_out,
                potasio_in=potasio_in, sodio_in=sodio_in,
                corriente_A=corriente_A, dt_s=dt_s,
                flujo_anolito_mL_min=flujo_anolito_mL_min,
                flujo_catolito_mL_min=flujo_catolito_mL_min,
                utilizacion_max_flujo=utilizacion_max_flujo,
                transaction_id=transaction_id,
            )
        except BaseException:
            if self.tank_hal is not None:
                try:
                    self.detener_tanques()
                except Exception:
                    pass
            raise

    def _inyectar_electrolitos_impl(self, dopamina, cortisol, serotonina,
                              volatilidad, gap, *, potasio_out=None,
                              sodio_out=None, potasio_in=None, sodio_in=None,
                              corriente_A=None, dt_s=0.0,
                              flujo_anolito_mL_min=None,
                              flujo_catolito_mL_min=None,
                              utilizacion_max_flujo=1.0, transaction_id=None):
        dop = _bounded(dopamina, "dopamina", 0.5)
        cort = _bounded(cortisol, "cortisol", 0.3)
        sero = _bounded(serotonina, "serotonina", 0.5)
        vol = _finito(volatilidad, "volatilidad")
        gap_valor = _finito(gap, "gap")
        dt = _finito(dt_s, "dt_s")
        if dt < 0.0:
            raise ValueError("dt_s no puede ser negativo")
        if corriente_A is not None:
            _finito(corriente_A, "corriente_A")
        _finito(utilizacion_max_flujo, "utilizacion_max_flujo")
        iones_actualizados = {
            "potasio_out": _concentracion_ionica_mM(
                potasio_out, "potasio_out", self.iones_mM["potasio_out"]),
            "sodio_out": _concentracion_ionica_mM(
                sodio_out, "sodio_out", self.iones_mM["sodio_out"]),
            "potasio_in": _concentracion_ionica_mM(
                potasio_in, "potasio_in", self.iones_mM["potasio_in"]),
            "sodio_in": _concentracion_ionica_mM(
                sodio_in, "sodio_in", self.iones_mM["sodio_in"]),
        }
        huella_solicitud = None
        if transaction_id is not None and (corriente_A is not None or dt > 0.0):
            huella_solicitud = (
                "inyectar",
                0.0 if corriente_A is None else _finito(corriente_A, "corriente_A"),
                dt,
                None if flujo_anolito_mL_min is None else _finito(
                    flujo_anolito_mL_min, "flujo_anolito_mL_min"),
                None if flujo_catolito_mL_min is None else _finito(
                    flujo_catolito_mL_min, "flujo_catolito_mL_min"),
                _finito(utilizacion_max_flujo, "utilizacion_max_flujo"),
            )
            recibo_duplicado = self._recibo_si_duplicada(
                transaction_id, huella_solicitud)
            if recibo_duplicado is not None:
                return recibo_duplicado
        tanques = (self.tank_hal.read().to_dict()
                   if self.tank_hal is not None else self.tanques)
        if self.tank_hal is not None and (corriente_A is not None or dt > 0.0):
            flujo_anolito_mL_min, flujo_catolito_mL_min = (
                self._comandar_para_corriente(
                    0.0 if corriente_A is None else corriente_A,
                    dt,
                    flujo_anolito_mL_min,
                    flujo_catolito_mL_min,
                    utilizacion_max_flujo,
                )
            )
            tanques = self.tanques
        elif corriente_A is not None and flujo_anolito_mL_min is None and tanques:
            flujo_anolito_mL_min = tanques.get("flow_anolito_mL_min")
            flujo_catolito_mL_min = tanques.get("flow_catolito_mL_min")
        self.dopamina = dop
        self.cortisol = cort
        self.serotonina = sero
        self.volatilidad = vol
        self.gap = gap_valor
        self.iones_mM = iones_actualizados
        self.tanques = tanques
        self.ciclos += 1
        if corriente_A is not None or dt > 0.0:
            return self.paso_electroquimico(
                0.0 if corriente_A is None else corriente_A, dt,
                flujo_anolito_mL_min=flujo_anolito_mL_min,
                flujo_catolito_mL_min=flujo_catolito_mL_min,
                utilizacion_max_flujo=utilizacion_max_flujo,
                transaction_id=transaction_id,
                  huella_transaccion=huella_solicitud)
        return None

    def estado_bateria(self, reserva_externa=None):
        if self.tank_hal is not None:
            self.tanques = self.tank_hal.read().to_dict()
        modo = estado_homeostatico(
            {"dopamina_D": self.dopamina, "cortisol_C": self.cortisol,
             "serotonina_S": self.serotonina, **self.iones_mM},
            {"volatilidad": self.volatilidad, "gap": self.gap})
        soc_neg, soc_pos = self._soc()
        delta_soc = soc_neg - soc_pos
        if self._fault_flag:
            _modo_electroq = 'FAULT'
        else:
            _ult = self.ultimo_paso or {}
            _I_ap = float(_ult.get('corriente_aplicada_A', 0.0) or 0.0)
            if not _ult:
                _modo_electroq = 'IDLE'
            elif _I_ap > 0.0:
                _modo_electroq = 'CHARGE'
            elif _I_ap < 0.0:
                _modo_electroq = 'DISCHARGE'
            else:
                _modo_electroq = 'IDLE'
        _V_t = float(self.voltaje_terminal)
        _I_last = float((self.ultimo_paso or {}).get('corriente_aplicada_A', 0.0) or 0.0)
        _P_celda = _V_t * _I_last
        # H58: P_bomba desde Q y ΔP del HAL (η_bomba configurable)
        _tq = self.tanques or {}
        _q_neg_L_s = float(_tq.get("flow_anolito_mL_min", 0.0) or 0.0) / 60000.0
        _q_pos_L_s = float(_tq.get("flow_catolito_mL_min", 0.0) or 0.0) / 60000.0
        _dp_Pa = float(_tq.get("delta_p_kPa", 0.0) or 0.0) * 1000.0
        import os as _os_h58
        _eta_b = float(_os_h58.getenv("CATEDRALX_VRFB_PUMP_EFFICIENCY", "0.65"))
        _P_bomba_calc = (_q_neg_L_s + _q_pos_L_s) * _dp_Pa / max(_eta_b, 1e-6)
        _P_bomba = _P_bomba_calc
        _P_neta = _P_celda - _P_bomba
        _rebalanceo_req = abs(delta_soc) > 0.10
        reserva_ok = soc_neg > self.soc_min and soc_pos > self.soc_min
        if reserva_externa is not None:
            reserva_ok = reserva_ok and reserva_externa is True
        energia_ok = bool(
            modo["operaciones_permitidas"]
            and reserva_ok
            and not self._fault_flag
            and abs(delta_soc) <= 0.10
        )
        return {
            "arquitectura": {
                "celda_unica": "REASON",
                "celda": "REASON",
                "tanques": {
                    "anolito": "OPTIMIZE/homeostasis (BateriaVanadioReal)",
                    "catolito": "OPTIMIZE/homeostasis (BateriaVanadioReal)",
                },
                "flujo": "modo (DISCHARGE|CHARGE|IDLE|FAULT) sobre celda unica",
                "nota_canon": "modo != tanque; tanques son variables electroquimicas",
            },
            "anolito": dict(self.anolito),
            "catolito": dict(self.catolito),
            "inventarios_mol": dict(self.inventarios_mol),
            "concentraciones_M": self._concentraciones_M(),
            "protones_mol": dict(self.protones_mol),
            "soc_anolito": soc_neg,
            "soc_catolito": soc_pos,
            "soc": min(soc_neg, soc_pos),
            "delta_SOC": round(delta_soc, 6),
            "modo_electroquimico": _modo_electroq,
            "P_celda_W": round(_P_celda, 6),
            "P_bomba_W": round(_P_bomba, 6),
            "P_neta_W": round(_P_neta, 6),
            "rebalanceo": {"requested": _rebalanceo_req, "reason": "delta_SOC_gt_0.10" if _rebalanceo_req else None},
            "reserva_ok": reserva_ok,
            "potencial_celda": round(self.potencial_celda, 6),
            "voltaje_ocv_V": self.potencial_celda,
            "voltaje_terminal_V": self.voltaje_terminal,
            "carga_neta_C": self.carga_neta_C,
            "energia_neta_J": self.energia_neta_J,
            "tiempo_operacion_s": self.tiempo_operacion_s,
            "ultimo_paso": dict(self.ultimo_paso) if self.ultimo_paso else None,
            "perdida_autodescarga": self.perdida,
            "autodescarga_aplicada_mol": 0.0,
            "modo": modo["modo_operativo"],
            "modo_base": modo["modo_base"],
            "beta_precision": modo["beta_precision"],
            "sensibilidad": modo["sensibilidad"],
            "ghk_membrana_mV": modo["ghk_membrana_mV"],
            "agresividad_base": modo["agresividad_base"],
            "umbral_minimo": modo["umbral_minimo"],
            # Seguridad operativa y gate energetico son compuertas distintas.
            "seguridad_operativa_ok": modo["operaciones_permitidas"],
            # energia_neta_J si esta modelada; la energia disponible almacenada no.
            "energia_modelada": False,
            "energia_disponible": None,
            # Alias heredado estricto: seguridad + reserva + sin FAULT + balance SOC.
            "energia_ok": energia_ok,
            # estado_bateria describe estado; no autoriza ejecucion.
            "ejecucion": False,
            "authorization_ok": False,
            "orders_allowed": modo["orders_allowed"],
            "corazon": {
                "modo_electroquimico": _modo_electroq,
                "nota_canon": "modo != tanque; rol por modo, no por repo",
                "V2_reducido": self.anolito["V2"],
                "V3_oxidado": self.anolito["V3"],
                "V4_reducido_VO2": self.catolito["VO2"],
                "V5_oxidado_VO2_plus": self.catolito["VO2_plus"],
                "flujo_efectivo_mL_min": (self.tanques or {}).get("flow_effective_mL_min"),
                "equilibrio_agua_drift_mL": (self.tanques or {}).get("water_balance_drift_mL"),
            },
            "iones_mM": dict(self.iones_mM),
            "tanques": dict(self.tanques) if self.tanques else None,
        }

def _finito(valor, nombre):
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser finito")
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{nombre} debe ser finito") from exc
    if not math.isfinite(numero):
        raise ValueError(f"{nombre} debe ser finito")
    return numero

def calcular_ocv_vrfb(v2_M, v3_M, v4_M, v5_M, h_pos_M, temperatura_c=25.0):
    # E = E0' + RT/F ln([V2][V5][H+]^2 / ([V3][V4]))
    valores = [_finito(v, n) for v, n in [
        (v2_M, "v2_M"), (v3_M, "v3_M"), (v4_M, "v4_M"),
        (v5_M, "v5_M"), (h_pos_M, "h_pos_M")]]
    if any(v <= 0.0 for v in valores):
        raise ValueError("concentraciones VRFB deben ser positivas")
    temp = _finito(temperatura_c, "temperatura_c")
    if temp <= -273.15:
        raise ValueError("temperatura_c debe ser mayor que -273.15")
    v2, v3, v4, v5, h = valores
    razon = v2 * v5 * h * h / (v3 * v4)
    return float(1.26 + (8.314 * (temp + 273.15) / 96485.0) * math.log(razon))
