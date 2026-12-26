"""Capa de bus físico I2C/UART para PERCEIVE (sensores TRPV1/Piezo2).

- MockBusHAL: valores simulados (para tests y modo sin hardware).
- I2CBusHAL: lectura real por I2C (smbus2, si está instalado).
- UARTBusHAL: lectura real por UART (pyserial, si está instalado).

Los sensores son módulos externos que reportan estímulos crudos:
  TRPV1 -> temperatura/nocicepción (calor)
  Piezo2 -> presión/mecanorrecepción (carga, presión en tanques)

La saturación (Hill) NO se hace aquí: la hace PERCEIVE/sensors.py.
El bus solo entrega estímulos crudos.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass
class RawStimulus:
    """Estímulo crudo de un sensor físico, sin procesar."""
    trpv1_temp_C: float = 25.0        # temperatura (calor nociceptivo si > 43)
    trpv1_stress_raw: float = 0.0     # estrés normalizado 0..1 (opcional, si el módulo ya lo da)
    piezo2_pressure_kPa: float = 0.0  # presión mecánica (tanques, cola de datos)
    piezo2_load_raw: float = 0.0      # carga normalizada 0..1
    timestamp: float = 0.0

    def to_dict(self) -> dict:
        return {
            "trpv1_temp_C": self.trpv1_temp_C,
            "trpv1_stress_raw": self.trpv1_stress_raw,
            "piezo2_pressure_kPa": self.piezo2_pressure_kPa,
            "piezo2_load_raw": self.piezo2_load_raw,
            "timestamp": self.timestamp,
        }


@runtime_checkable
class BusHAL(Protocol):
    def read_stimulus(self) -> RawStimulus: ...
    def close(self) -> None: ...


class MockBusHAL:
    """Bus simulado: valores controlables por test."""
    def __init__(self) -> None:
        self._stim = RawStimulus()

    def set_stimulus(self, **kw) -> None:
        for k, v in kw.items():
            if hasattr(self._stim, k):
                setattr(self._stim, k, v)

    def read_stimulus(self) -> RawStimulus:
        return self._stim

    def close(self) -> None:
        pass


class I2CBusHAL:
    """Bus I2C real (ej. Raspberry Pi). Requiere smbus2."""
    def __init__(self, bus_id: int = 1, addr_trpv1: int = 0x48, addr_piezo2: int = 0x49):
        try:
            from smbus2 import SMBus  # type: ignore
        except ImportError as exc:
            raise ImportError("I2CBusHAL requiere smbus2 (pip install smbus2)") from exc
        self._bus = SMBus(bus_id)
        self._addr_trpv1 = addr_trpv1
        self._addr_piezo2 = addr_piezo2

    def read_stimulus(self) -> RawStimulus:
        import time
        # Ejemplo: TRPV1 devuelve temp como entero x100 (0xHHLL). Ajustar al módulo real.
        raw_trpv1 = self._bus.read_word_data(self._addr_trpv1, 0x00)
        temp_C = (raw_trpv1 & 0xFFFF) / 100.0
        raw_piezo2 = self._bus.read_word_data(self._addr_piezo2, 0x00)
        pressure_kPa = (raw_piezo2 & 0xFFFF) / 10.0
        return RawStimulus(
            trpv1_temp_C=temp_C,
            piezo2_pressure_kPa=pressure_kPa,
            timestamp=time.time(),
        )

    def close(self) -> None:
        self._bus.close()


class UARTBusHAL:
    """Bus UART real. Requiere pyserial. Protocolo: línea JSON por sensor."""
    def __init__(self, port: str = "/dev/ttyUSB0", baud: int = 115200):
        try:
            import serial  # type: ignore
        except ImportError as exc:
            raise ImportError("UARTBusHAL requiere pyserial (pip install pyserial)") from exc
        self._ser = serial.Serial(port, baud, timeout=0.5)

    def read_stimulus(self) -> RawStimulus:
        import json, time
        line = self._ser.readline()
        if not line:
            return RawStimulus(timestamp=time.time())
        try:
            data = json.loads(line.decode("utf-8").strip())
        except Exception:
            return RawStimulus(timestamp=time.time())
        return RawStimulus(
            trpv1_temp_C=float(data.get("trpv1_temp_C", 25.0)),
            trpv1_stress_raw=float(data.get("trpv1_stress_raw", 0.0)),
            piezo2_pressure_kPa=float(data.get("piezo2_pressure_kPa", 0.0)),
            piezo2_load_raw=float(data.get("piezo2_load_raw", 0.0)),
            timestamp=time.time(),
        )

    def close(self) -> None:
        self._ser.close()


def make_bus() -> BusHAL:
    """Factory: lee CHALAMANDRA_BUS ('mock'|'i2c'|'uart'). Por defecto mock."""
    kind = os.getenv("CATEDRALX_BUS", "mock").strip().lower()
    if kind == "i2c":
        return I2CBusHAL()
    if kind == "uart":
        return UARTBusHAL()
    return MockBusHAL()
