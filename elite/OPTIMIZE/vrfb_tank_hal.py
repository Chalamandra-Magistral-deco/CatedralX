"""HAL de tanques VRFB del Corazón Biomimético Dual (OPTIMIZE)."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Literal, Protocol, runtime_checkable

ContactorState = Literal["OFF", "CHARGE", "DISCHARGE"]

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
        if self.perceive_open and self.output_open:
            raise ValueError("cortocircuito hidráulico: PERCEIVE y salida abiertas")
        if not (0.0 <= self.pump_pwm_anolito <= 100.0 and 0.0 <= self.pump_pwm_catolito <= 100.0):
            raise ValueError("PWM fuera de rango [0,100]")

@runtime_checkable
class VRFBTankHAL(Protocol):
    def read(self) -> TankTelemetry: ...
    def apply(self, cmd: TankCommand) -> None: ...
    def emergency_stop(self) -> None: ...

class MockVRFBTankHAL:
    def __init__(self, volume_mL: float = 1000.0, q_max_mL_min: float = 120.0):
        self.volume_mL = volume_mL
        self.q_max = q_max_mL_min
        self.level_a = 500.0
        self.level_c = 500.0
        self.temp_a = 25.0
        self.temp_c = 25.0
        self.flow_a = 0.0
        self.flow_c = 0.0
        self.pwm_a = 0.0
        self.pwm_c = 0.0
        self.perceive_open = False
        self.output_open = False
        self.contactor: ContactorState = "OFF"
        self.leak = False

    def read(self) -> TankTelemetry:
        return TankTelemetry(
            timestamp=0.0,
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
            delta_p_kPa=0.0,
        )

    def apply(self, cmd: TankCommand) -> None:
        cmd.validate()
        if cmd.emergency_isolate:
            self.pwm_a = self.pwm_c = 0.0
            self.flow_a = self.flow_c = 0.0
            self.perceive_open = False
            self.output_open = False
            self.contactor = "OFF"
            return
        self.pwm_a = cmd.pump_pwm_anolito
        self.pwm_c = cmd.pump_pwm_catolito
        self.flow_a = (self.pwm_a / 100.0) * self.q_max if cmd.perceive_open else 0.0
        self.flow_c = (self.pwm_c / 100.0) * self.q_max if cmd.perceive_open else 0.0
        self.perceive_open = cmd.perceive_open
        self.output_open = cmd.output_open
        self.contactor = cmd.contactor

    def emergency_stop(self) -> None:
        self.apply(TankCommand(0.0, 0.0, 0.0, emergency_isolate=True))

def effective_flow_mL_min(q_a: float, q_c: float) -> float:
    return min(q_a, q_c)
