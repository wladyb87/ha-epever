"""Constants for the EPEVER integration."""

DOMAIN = "epever"
CONF_PORT = "port"
CONF_BAUDRATE = "baudrate"
CONF_TIMEOUT = "timeout"
CONF_CONTROLLERS = "controllers"

DEFAULT_PORT = "/dev/ttyACM0"
DEFAULT_BAUDRATE = 115200
DEFAULT_TIMEOUT = 3
MESSAGE_WAIT_SECONDS = 0.05
DEFAULT_SCAN_INTERVAL = 5
CONTROLLER_NAMES = {1: "Parcheggio 1", 2: "Tettoia", 3: "Parcheggio 2", 4: "Prato"}

PLATFORMS = ["sensor", "binary_sensor"]

# Register map copied from the user's working Home Assistant Modbus YAML.
# Addresses are Modbus register addresses exactly as supplied.
SENSORS = (
    {
        "key": "pv_voltage",
        "name": "Tensione FV",
        "address": 12544,
        "count": 1,
        "kind": "u16",
        "scale": 0.01,
        "unit": "V",
        "device_class": "voltage",
    },
    {
        "key": "pv_current",
        "name": "Corrente FV",
        "address": 12545,
        "count": 1,
        "kind": "u16",
        "scale": 0.01,
        "unit": "A",
        "device_class": "current",
    },
    {
        "key": "pv_power",
        "name": "Potenza FV",
        "address": 12546,
        "count": 2,
        "kind": "u32_swap",
        "scale": 0.01,
        "unit": "W",
        "device_class": "power",
    },
    {
        "key": "charge_current",
        "name": "Corrente Carica",
        "address": 12549,
        "count": 1,
        "kind": "u16",
        "scale": 0.01,
        "unit": "A",
        "device_class": "current",
    },
    {
        "key": "charge_power",
        "name": "Potenza Carica",
        "address": 12550,
        "count": 2,
        "kind": "u32_swap",
        "scale": 0.01,
        "unit": "W",
        "device_class": "power",
    },
    {
        "key": "battery_voltage",
        "name": "Tensione Batteria",
        "address": 13082,
        "count": 1,
        "kind": "u16",
        "scale": 0.01,
        "unit": "V",
        "device_class": "voltage",
    },
    {
        "key": "controller_temperature",
        "name": "Temperatura Regolatore",
        "address": 12561,
        "count": 1,
        "kind": "i16",
        "scale": 0.01,
        "unit": "°C",
        "device_class": "temperature",
        "scan_interval": 30,
    },
    {
        "key": "daily_energy",
        "name": "Energia Giornaliera",
        "address": 13068,
        "count": 2,
        "kind": "u32_swap",
        "scale": 0.01,
        "unit": "kWh",
        "device_class": "energy",
        "state_class": "total_increasing",
        "scan_interval": 60,
    },
    {
        "key": "monthly_energy",
        "name": "Energia Mensile",
        "address": 13070,
        "count": 2,
        "kind": "u32_swap",
        "scale": 0.01,
        "unit": "kWh",
        "device_class": "energy",
        "state_class": "total_increasing",
        "scan_interval": 300,
    },
    {
        "key": "yearly_energy",
        "name": "Energia Annuale",
        "address": 13072,
        "count": 2,
        "kind": "u32_swap",
        "scale": 0.01,
        "unit": "kWh",
        "device_class": "energy",
        "state_class": "total_increasing",
        "scan_interval": 300,
    },
    {
        "key": "total_energy",
        "name": "Energia Totale",
        "address": 13074,
        "count": 2,
        "kind": "u32_swap",
        "scale": 0.01,
        "unit": "kWh",
        "device_class": "energy",
        "state_class": "total_increasing",
        "scan_interval": 300,
    },
    {
        "key": "battery_status",
        "name": "Stato Batteria",
        "address": 12800,
        "count": 1,
        "kind": "u16",
        "scale": 1,
        "unit": None,
        "device_class": None,
    },
    {
        "key": "charging_status",
        "name": "Stato Carica",
        "address": 12801,
        "count": 1,
        "kind": "u16",
        "scale": 1,
        "unit": None,
        "device_class": None,
    },
)


# Source keys for the virtual device. All reuse existing coordinator data.
AGGREGATE_KEYS = (
    "charge_current", "pv_current", "charge_power", "pv_power",
    "daily_energy", "monthly_energy", "yearly_energy", "total_energy",
    "battery_voltage",
)
