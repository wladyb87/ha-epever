"""Physical and decoded sensor entities grouped by serial bus and slave ID."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SENSORS
from .poller import battery_status, charge_phase

DEVICE_CLASSES = {
    "voltage": SensorDeviceClass.VOLTAGE, "current": SensorDeviceClass.CURRENT,
    "power": SensorDeviceClass.POWER, "temperature": SensorDeviceClass.TEMPERATURE,
    "energy": SensorDeviceClass.ENERGY,
}


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    entities = []
    for controller in coordinator.controllers:
        entities.extend(EpeverSensor(coordinator, entry.entry_id, controller, spec) for spec in SENSORS)
        entities.append(EpeverDecodedSensor(coordinator, entry.entry_id, controller, "charge_phase"))
        entities.append(EpeverDecodedSensor(coordinator, entry.entry_id, controller, "battery_status_decoded"))
    async_add_entities(entities)


class EpeverBaseSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, bus_id, controller, key, name):
        super().__init__(coordinator)
        self.slave = int(controller["slave"])
        self.key = key
        # The config entry ID identifies the bus even if controllers have
        # identical slave IDs on different adapters. It is stable on HACS updates.
        device_id = f"{bus_id}_slave_{self.slave}"
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="EPEVER",
            model="Regolatore solare serie Tracer",
            name=f"EPEVER {controller['name']}",
        )

    def _raw(self, key):
        if not self.coordinator.last_update_success:
            return None
        return (self.coordinator.data or {}).get(self.slave, {}).get(key)


class EpeverSensor(EpeverBaseSensor):
    def __init__(self, coordinator, bus_id, controller, spec):
        super().__init__(coordinator, bus_id, controller, spec["key"], spec["name"])
        # Keep the raw registers for diagnostic use, but avoid duplicate
        # active sensors in normal use. Reading takes place in the coordinator.
        if spec["key"] in ("battery_status", "charging_status"):
            self._attr_name = f"{spec['name']} Grezzo"
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_entity_registry_enabled_default = False
        self._attr_native_unit_of_measurement = spec["unit"]
        if spec["device_class"]:
            self._attr_device_class = DEVICE_CLASSES[spec["device_class"]]
        if spec.get("state_class"):
            self._attr_state_class = SensorStateClass(spec["state_class"])
        self._attr_suggested_display_precision = 2 if spec["scale"] != 1 else 0

    @property
    def native_value(self):
        return self._raw(self.key)

    @property
    def available(self):
        return self.native_value is not None


class EpeverDecodedSensor(EpeverBaseSensor):
    def __init__(self, coordinator, bus_id, controller, key):
        name = "Fase Ricarica" if key == "charge_phase" else "Stato Batteria"
        super().__init__(coordinator, bus_id, controller, key, name)
        self._attr_icon = "mdi:battery-charging" if key == "charge_phase" else "mdi:car-battery"

    @property
    def native_value(self):
        if self.key == "charge_phase":
            return charge_phase(self._raw("charging_status"))
        return battery_status(self._raw("battery_status"))

    @property
    def available(self):
        # The original charge-phase template explicitly says Non disponibile.
        # The battery-status template is unavailable when its numeric source is missing.
        return self.key == "charge_phase" or self.native_value is not None
