"""Read-only Modbus RTU (function 04). No dependency on HA's YAML Modbus hub."""
from __future__ import annotations

import time

from .const import MESSAGE_WAIT_SECONDS


class ModbusError(Exception):
    """Invalid or unsuccessful Modbus response."""


class ModbusTimeout(ModbusError):
    """The addressed device did not return a complete frame."""


class SerialPortError(ModbusError):
    """Serial adapter is unavailable."""


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def with_crc(data: bytes) -> bytes:
    return data + crc16(data).to_bytes(2, "little")


def check_crc(frame: bytes) -> None:
    if len(frame) < 5 or crc16(frame[:-2]) != int.from_bytes(frame[-2:], "little"):
        raise ModbusError("CRC Modbus non valido")


def decode_registers(registers: list[int], kind: str, scale: float) -> int | float:
    if kind == "u16" and len(registers) == 1:
        raw = registers[0]
    elif kind == "i16" and len(registers) == 1:
        raw = registers[0] if registers[0] < 0x8000 else registers[0] - 0x10000
    elif kind == "u32_swap" and len(registers) == 2:
        # Lower word at the first register: HA uint32 + swap: word.
        raw = (registers[1] << 16) | registers[0]
    else:
        raise ModbusError(f"Tipo o lunghezza dati non validi: {kind}")
    return int(raw) if scale == 1 else round(raw * scale, 2)


class EpeverSerial:
    """A serial session shared sequentially by every slave on one bus.

    Use only from an executor thread with a context manager.
    """

    def __init__(self, port: str, baudrate: int, timeout: float):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self._serial = None
        self._last_activity = 0.0

    def __enter__(self):
        import serial

        try:
            self._serial = serial.Serial(
                port=self.port, baudrate=self.baudrate, bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE,
                timeout=self.timeout, write_timeout=self.timeout,
                exclusive=True,
            )
        except (OSError, ValueError, serial.SerialException) as err:
            raise SerialPortError(f"Errore porta {self.port}: {err}") from err
        self._last_activity = time.monotonic()
        return self

    def __exit__(self, *_exc):
        if self._serial is not None:
            self._serial.close()
            self._serial = None

    def _read_exact(self, size: int, deadline: float) -> bytes:
        result = bytearray()
        while len(result) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ModbusTimeout("Risposta Modbus incompleta o assente")
            self._serial.timeout = remaining
            chunk = self._serial.read(size - len(result))
            if not chunk:
                raise ModbusTimeout("Risposta Modbus incompleta o assente")
            result.extend(chunk)
        return bytes(result)

    def read_input_registers(self, slave: int, address: int, count: int) -> list[int]:
        import serial

        if self._serial is None:
            raise SerialPortError("Porta seriale non aperta")
        if not (1 <= slave <= 247 and 0 <= address <= 65535 and 1 <= count <= 125):
            raise ValueError("Parametri Modbus non validi")
        gap = MESSAGE_WAIT_SECONDS - (time.monotonic() - self._last_activity)
        if gap > 0:
            time.sleep(gap)
        request = with_crc(bytes([slave, 4]) + address.to_bytes(2, "big") + count.to_bytes(2, "big"))
        try:
            self._serial.reset_input_buffer()
            self._serial.write(request)
            self._serial.flush()
            deadline = time.monotonic() + self.timeout
            header = self._read_exact(3, deadline)
            if header[0] != slave:
                raise ModbusError("Slave ID inatteso")
            if header[1] == 0x84:
                frame = header + self._read_exact(2, deadline)
                check_crc(frame)
                raise ModbusError(f"Eccezione Modbus {header[2]}")
            if header[1] != 4 or header[2] != 2 * count:
                raise ModbusError("Funzione o lunghezza risposta Modbus inattesa")
            frame = header + self._read_exact(header[2] + 2, deadline)
            check_crc(frame)
            return [int.from_bytes(frame[i:i+2], "big") for i in range(3, len(frame)-2, 2)]
        except (OSError, serial.SerialException) as err:
            raise SerialPortError(f"Errore comunicazione {self.port}: {err}") from err
        finally:
            self._last_activity = time.monotonic()


def probe(port: str, baudrate: int, timeout: float, slave: int) -> None:
    """Validate communication by reading a register from the original YAML."""
    with EpeverSerial(port, baudrate, timeout) as client:
        client.read_input_registers(slave, 12544, 1)
