"""Decode A/B-series EPEVER battery and charging equipment status.

References: Controller Communication Instruction v2.5, 0x3200 and 0x3201.
Only existing input registers are used. No load or discrete-input register
is added. Some codes are firmware/model dependent; this is monitoring, not
a substitute for the protections built into the regulator.
"""
from __future__ import annotations

from dataclasses import dataclass

# 0x3200 bits 3-0 (battery voltage) and 7-4 (battery temperature).
_BATTERY_VOLTAGE = {
    0: None,
    1: "Sovratensione batteria",
    2: "Sottotensione batteria",
    3: "Scarica eccessiva batteria",
    4: "Anomalia batteria",
}
_BATTERY_TEMP = {
    0: None,
    1: "Temperatura batteria elevata",
    2: "Temperatura batteria bassa",
}

# 0x3201 documented fault flags for charging equipment.
# D12 wording differs in older protocol maps, so use a conservative label.
_CHARGING_FLAGS = (
    (4, "Cortocircuito ingresso FV"),
    (6, "Squilibrio circuiti interni"),
    (7, "Anomalia MOSFET circuito carico"),
    (8, "Cortocircuito circuito carico"),
    (9, "Sovracorrente circuito carico"),
    (10, "Sovracorrente ingresso FV"),
    (11, "Anomalia MOSFET anti-inversione"),
    (12, "Anomalia MOSFET carica o anti-inversione"),
    (13, "Anomalia MOSFET carica"),
)
_PV_INPUT = {
    2: "Tensione ingresso FV elevata",
    3: "Anomalia tensione ingresso FV",
}


@dataclass(frozen=True)
class AlarmReport:
    faults: tuple[str, ...]
    unknown: tuple[str, ...]
    device_fault: bool | None

    @property
    def state(self) -> bool | None:
        # A known alarm is never masked by missing data from another source.
        if self.faults:
            return True
        if self.unknown:
            return None
        return False

    @property
    def description(self) -> str | None:
        if self.state is None:
            return None
        if self.state is False:
            return "Normale"
        # HA limits a state string to 255 characters. Keep the whole list
        # separately in attributes, rather than truncating a label mid-word.
        suffix = "; dati incompleti" if self.unknown else ""
        if self.device_fault and len(self.faults) > 1:
            labels = self.faults[1:]  # Prefer a specific cause in the visible state.
        else:
            labels = self.faults
        result = "; ".join(labels) + suffix
        if len(result) <= 255:
            return result
        kept = []
        for label in labels:
            candidate = "; ".join(kept + [label])
            if len(candidate) + len(suffix) + 32 > 255:
                break
            kept.append(label)
        remaining = len(labels) - len(kept)
        return "; ".join(kept) + f"; +{remaining} altre anomalie" + suffix

    def attributes(self) -> dict:
        return {
            "anomalie": list(self.faults),
            "dati_incompleti": list(self.unknown),
            "guasto_modbus": self.device_fault,
        }


def _valid_word(value) -> bool:
    return type(value) is int and 0 <= value <= 0xFFFF


def decode_alarm(battery: int | None, charging: int | None) -> AlarmReport:
    """Return all documented active warning/faults and missing/unknown fields."""
    faults: list[str] = []
    unknown: list[str] = []
    device_fault = None

    if _valid_word(charging):
        device_fault = bool(charging & (1 << 1))
        if device_fault:
            faults.append("Guasto regolatore")
        for bit, label in _CHARGING_FLAGS:
            if charging & (1 << bit):
                faults.append(label)
        # 0 = normal; 1 = no input power, which is not an alarm (e.g. at night).
        pv_status = (charging >> 14) & 3
        if pv_status in _PV_INPUT:
            faults.append(_PV_INPUT[pv_status])
    else:
        unknown.append("Stato carica non disponibile")

    if _valid_word(battery):
        voltage_status = battery & 0x0F
        temperature_status = (battery >> 4) & 0x0F
        for code, mapping, label in (
            (voltage_status, _BATTERY_VOLTAGE, "Codice tensione batteria"),
            (temperature_status, _BATTERY_TEMP, "Codice temperatura batteria"),
        ):
            if code not in mapping:
                unknown.append(f"{label} non riconosciuto ({code})")
            elif mapping[code]:
                faults.append(mapping[code])
        if battery & (1 << 8):
            faults.append("Resistenza interna batteria anomala")
        if battery & (1 << 15):
            faults.append("Tensione nominale batteria non riconosciuta")
    else:
        unknown.append("Stato batteria non disponibile")

    return AlarmReport(tuple(faults), tuple(unknown), device_fault)


def controller_alarm(coordinator, slave: int) -> AlarmReport:
    if not coordinator.last_update_success:
        return decode_alarm(None, None)
    values = (coordinator.data or {}).get(slave, {})
    return decode_alarm(values.get("battery_status"), values.get("charging_status"))


def plant_alarm(reports: list[AlarmReport]) -> bool | None:
    if any(report.state is True for report in reports):
        return True
    if reports and all(report.state is False for report in reports):
        return False
    return None
