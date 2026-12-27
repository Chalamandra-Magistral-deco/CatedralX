"""HAL de tanques VRFB del Corazón Biomimético Dual (OPTIMIZE)."""
from __future__ import annotations
import math
from dataclasses import dataclass, asdict
from typing import Literal, Protocol, runtime_checkable

ContactorState = Literal["OFF", "CHARGE", "DISCHARGE"]
_CONTACTORES = ("OFF", "CHARGE", "DISCHARGE")

def _finito_hal(nombre, valor):
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser finito")
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{nombre} debe ser finito") from exc
    if not math.isfinite(numero):
        raise ValueError(f"{nombre} debe ser finito")
    return numero

@dataclass
class TankTelemetry:
    timestamp: float
    level_anolito_mL: float
    level_catolito_mL: float
    temp_anolito_C: float
    temp_catolito_C: float
    flow_anolito_mL_min: float
    flow_catolito_mL_min: float
    pump_pwm_anolito: float
    pump_pwm_catolito: float
    perceive_open: bool
    output_open: bool
    contactor: ContactorState = "OFF"
    leak: bool = False
    delta_p_kPa: float = 0.0
    q_max_bomba_mL_min: float = 0.0

    @property
    def flow_effective_mL_min(self) -> float:
        return min(self.flow_anolito_mL_min, self.flow_catolito_mL_min)

    @property
    def water_balance_drift_mL(self) -> float:
        return self.level_anolito_mL - self.level_catolito_mL

    def to_dict(self) -> dict:
        d = asdict(self)
        d["flow_effective_mL_min"] = self.flow_effective_mL_min
        d["water_balance_drift_mL"] = self.water_balance_drift_mL
        return d

@dataclass
class TankCommand:
    timestamp: float
    pump_pwm_anolito: float
    pump_pwm_catolito: float
    perceive_open: bool = False
    output_open: bool = False
    contactor: ContactorState = "OFF"
    emergency_isolate: bool = False

    def validate(self) -> None:
        if _finito_hal("timestamp", self.timestamp) < 0.0:
            raise ValueError("timestamp no puede ser negativo")
        for nombre in ("perceive_open", "output_open", "emergency_isolate"):
            if not isinstance(getattr(self, nombre), bool):
                raise ValueError(f"{nombre} debe ser bool")
        if self.contactor not in _CONTACTORES:
            raise ValueError(f"contactor inválido: {self.contactor!r}")
        if self.perceive_open and self.output_open:
            raise ValueError("cortocircuito hidráulico: PERCEIVE y salida abiertas")
        pwm_a = _finito_hal("pump_pwm_anolito", self.pump_pwm_anolito)
        pwm_c = _finito_hal("pump_pwm_catolito", self.pump_pwm_catolito)
        if not (0.0 <= pwm_a <= 100.0 and 0.0 <= pwm_c <= 100.0):
            raise ValueError("PWM fuera de rango [0,100]")

@runtime_checkable
class VRFBTankHAL(Protocol):
    def read(self) -> TankTelemetry: ...
    def apply(self, cmd: TankCommand) -> None: ...
    def emergency_stop(self) -> None: ...

class MockVRFBTankHAL:
    """Simulador determinista de tanques, bombas, válvulas y fuga.

    apply(cmd) avanza hasta cmd.timestamp con el comando anterior y luego
    instala el nuevo comando. read() no avanza el reloj.
    """

    def __init__(self, volume_mL: float = 1000.0, q_max_mL_min: float = 120.0, *,
                 nivel_inicial_mL: float = 500.0,
                 temperatura_inicial_C: float = 25.0,
                 temperatura_ambiente_C: float = 25.0,
                 tau_bomba_s: float = 0.0,
                 tau_termica_s: float = 300.0,
                 calentamiento_max_C: float = 5.0,
                 delta_p_max_kPa: float = 20.0,
                 fuga_mL_min: float = 0.0):
        self.volume_mL = _finito_hal("volume_mL", volume_mL)
        self.q_max = _finito_hal("q_max_mL_min", q_max_mL_min)
        nivel = _finito_hal("nivel_inicial_mL", nivel_inicial_mL)
        self.temp_ambiente = _finito_hal("temperatura_ambiente_C", temperatura_ambiente_C)
        temp = _finito_hal("temperatura_inicial_C", temperatura_inicial_C)
        self.tau_bomba_s = _finito_hal("tau_bomba_s", tau_bomba_s)
        self.tau_termica_s = _finito_hal("tau_termica_s", tau_termica_s)
        self.calentamiento_max_C = _finito_hal("calentamiento_max_C", calentamiento_max_C)
        self.delta_p_max_kPa = _finito_hal("delta_p_max_kPa", delta_p_max_kPa)
        self.fuga_mL_min = _finito_hal("fuga_mL_min", fuga_mL_min)
        if self.volume_mL <= 0.0 or self.q_max <= 0.0:
            raise ValueError("volumen y q_max deben ser positivos")
        if not 0.0 <= nivel <= self.volume_mL:
            raise ValueError("nivel_inicial_mL fuera de [0, volume_mL]")
        if temp <= -273.15 or self.temp_ambiente <= -273.15:
            raise ValueError("temperatura bajo cero absoluto")
        if self.tau_bomba_s < 0.0 or self.tau_termica_s <= 0.0:
            raise ValueError("tau_bomba_s >= 0 y tau_termica_s > 0")
        if min(self.calentamiento_max_C, self.delta_p_max_kPa, self.fuga_mL_min) < 0.0:
            raise ValueError("calentamiento, delta_p y fuga no pueden ser negativos")
        self.timestamp = 0.0
        self.level_a = self.level_c = nivel
        self.temp_a = self.temp_c = temp
        self.flow_a = self.flow_c = 0.0
        self.target_flow_a = self.target_flow_c = 0.0
        self.pwm_a = self.pwm_c = 0.0
        self.perceive_open = False
        self.output_open = False
        self.contactor: ContactorState = "OFF"
        self.leak = self.fuga_mL_min > 0.0

    def read(self) -> TankTelemetry:
        return TankTelemetry(
            timestamp=self.timestamp,
            level_anolito_mL=self.level_a,
            level_catolito_mL=self.level_c,
            temp_anolito_C=self.temp_a,
            temp_catolito_C=self.temp_c,
            flow_anolito_mL_min=self.flow_a,
            flow_catolito_mL_min=self.flow_c,
            pump_pwm_anolito=self.pwm_a,
            pump_pwm_catolito=self.pwm_c,
            perceive_open=self.perceive_open,
            output_open=self.output_open,
            contactor=self.contactor,
            leak=self.leak,
            delta_p_kPa=self.delta_p_max_kPa * min(self.flow_a, self.flow_c) / self.q_max,
            q_max_bomba_mL_min=self.q_max,
        )

    def _avanzar(self, timestamp: float) -> None:
        dt = timestamp - self.timestamp
        if dt == 0.0:
            return
        if self.tau_bomba_s == 0.0:
            self.flow_a = self.target_flow_a
            self.flow_c = self.target_flow_c
        else:
            alpha = 1.0 - math.exp(-dt / self.tau_bomba_s)
            self.flow_a += (self.target_flow_a - self.flow_a) * alpha
            self.flow_c += (self.target_flow_c - self.flow_c) * alpha
        perdida = self.fuga_mL_min * dt / 60.0
        self.level_a = max(0.0, self.level_a - perdida)
        self.level_c = max(0.0, self.level_c - perdida)
        if self.level_a <= 0.0:
            self.flow_a = self.target_flow_a = 0.0
        if self.level_c <= 0.0:
            self.flow_c = self.target_flow_c = 0.0
        alpha_t = 1.0 - math.exp(-dt / self.tau_termica_s)
        equilibrio_a = self.temp_ambiente + self.calentamiento_max_C * self.pwm_a / 100.0
        equilibrio_c = self.temp_ambiente + self.calentamiento_max_C * self.pwm_c / 100.0
        self.temp_a += (equilibrio_a - self.temp_a) * alpha_t
        self.temp_c += (equilibrio_c - self.temp_c) * alpha_t
        self.timestamp = timestamp

    def apply(self, cmd: TankCommand) -> None:
        cmd.validate()
        timestamp = _finito_hal("timestamp", cmd.timestamp)
        if timestamp < self.timestamp:
            raise ValueError("timestamp no monotónico")
        self._avanzar(timestamp)
        if cmd.emergency_isolate:
            self.pwm_a = self.pwm_c = 0.0
            self.flow_a = self.flow_c = 0.0
            self.target_flow_a = self.target_flow_c = 0.0
            self.perceive_open = False
            self.output_open = False
            self.contactor = "OFF"
            return
        self.pwm_a = float(cmd.pump_pwm_anolito)
        self.pwm_c = float(cmd.pump_pwm_catolito)
        self.perceive_open = cmd.perceive_open
        self.output_open = cmd.output_open
        self.contactor = cmd.contactor
        ruta_abierta = self.perceive_open ^ self.output_open
        self.target_flow_a = self.pwm_a / 100.0 * self.q_max if ruta_abierta and self.level_a > 0.0 else 0.0
        self.target_flow_c = self.pwm_c / 100.0 * self.q_max if ruta_abierta and self.level_c > 0.0 else 0.0
        if self.tau_bomba_s == 0.0:
            self.flow_a = self.target_flow_a
            self.flow_c = self.target_flow_c

    def emergency_stop(self) -> None:
        self.apply(TankCommand(self.timestamp, 0.0, 0.0, emergency_isolate=True))

def effective_flow_mL_min(q_a: float, q_c: float) -> float:
    a = _finito_hal("q_a", q_a)
    c = _finito_hal("q_c", q_c)
    if a < 0.0 or c < 0.0:
        raise ValueError("los flujos no pueden ser negativos")
    return min(a, c)
