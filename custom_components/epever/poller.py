"""Polling scheduler and human-readable status decoding; independent of HA."""
from __future__ import annotations

import logging
from math import fsum, isfinite
from threading import Lock
from time import monotonic

from .const import DEFAULT_SCAN_INTERVAL, SENSORS
from .modbus_rtu import EpeverSerial, ModbusError, ModbusTimeout, SerialPortError, decode_registers

_LOGGER = logging.getLogger(__name__)


def charge_phase(raw: int | None) -> str:
    if raw is None or raw < 0:
        return "Non disponibile"
    return ("Non in carica", "Float", "Boost", "Equalizzazione")[(int(raw) // 4) % 4]


def battery_status(raw: int | None) -> str | None:
    if raw is None:
        return None
    status = int(raw) % 16
    return {
        0: "Normale", 1: "Sovratensione", 2: "Sottotensione",
        3: "Scarica eccessiva", 4: "Anomalia batteria",
    }.get(status, f"Stato sconosciuto ({status})")


def normalize_slave_id(value) -> int:
    """HA's number selector returns a numeric value; keep the ID integral."""
    if isinstance(value, bool):
        raise ValueError("Slave ID non valido")
    number = float(value)
    if not isfinite(number) or not number.is_integer() or not 1 <= number <= 247:
        raise ValueError("Slave ID deve essere un intero da 1 a 247")
    return int(number)


def aggregate_reading(data, slaves, key: str) -> float | None:
    """Sum a sensor across the configured slaves (mean for battery voltage).

    A zero is a valid measurement. Missing/invalid values make this aggregate
    unavailable, never a misleading partial sum. Does not read the serial bus.
    """
    if not slaves or data is None:
        return None
    values = []
    for slave in slaves:
        value = data.get(slave, {}).get(key)
        if value is None or not isfinite(value):
            return None
        values.append(value)
    result = fsum(values)
    if key == "battery_voltage":
        result /= len(values)
    return round(result, 2)


class EpeverPoller:
    """One sequential polling session per configured serial bus.

    Cache only readings that are not due yet. Invalid readings are removed.
    On an unresponsive slave, skip the rest of that slave for this cycle.
    """

    def __init__(self, port, baudrate, timeout, controllers, *, client_factory=EpeverSerial, clock=monotonic):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.controllers = controllers
        self._client_factory = client_factory
        self._clock = clock
        self._values = {}
        self._last_attempt = {}
        self._lock = Lock()

    def read(self):
        with self._lock:
            now = self._clock()
            try:
                with self._client_factory(self.port, self.baudrate, self.timeout) as client:
                    for controller in self.controllers:
                        slave = int(controller["slave"])
                        values = self._values.setdefault(slave, {})
                        for spec in SENSORS:
                            key = (slave, spec["key"])
                            interval = spec.get("scan_interval", DEFAULT_SCAN_INTERVAL)
                            previous = self._last_attempt.get(key)
                            if previous is not None and now - previous < interval:
                                continue
                            self._last_attempt[key] = now
                            try:
                                registers = client.read_input_registers(slave, spec["address"], spec["count"])
                                values[spec["key"]] = decode_registers(registers, spec["kind"], spec["scale"])
                            except ModbusTimeout as err:
                                _LOGGER.debug("Slave %s senza risposta: %s", slave, err)
                                # Immediately make all readings for this slave unavailable.
                                # Clear its schedule so the next 30s cycle retries all registers.
                                values.clear()
                                for item in SENSORS:
                                    self._last_attempt.pop((slave, item["key"]), None)
                                break
                            except SerialPortError:
                                raise
                            except ModbusError as err:
                                values.pop(spec["key"], None)
                                _LOGGER.debug("Slave %s registro %s: %s", slave, spec["address"], err)
            except (SerialPortError, OSError):
                self._values.clear()
                self._last_attempt.clear()
                raise
            if not any(self._values.values()):
                raise ModbusError("Nessuna lettura disponibile dai regolatori configurati")
            # Never mutate a snapshot already delivered to Home Assistant.
            return {slave: dict(values) for slave, values in self._values.items()}
