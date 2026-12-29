"""Per-controller and aggregate problem sensors for EPEVER."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .alarms import controller_alarm, plant_alarm
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    entities = [
        EpeverControllerAlarm(coordinator, entry.entry_id, controller)
        for controller in coordinator.controllers
    ]
    entities.append(EpeverPlantAlarm(coordinator, entry.entry_id))
    async_add_entities(entities)


class EpeverControllerAlarm(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_name = "Allarme Regolatore"

    def __init__(self, coordinator, bus_id, controller):
        super().__init__(coordinator)
        self.slave = int(controller["slave"])
        device_id = f"{bus_id}_slave_{self.slave}"
        self._attr_unique_id = f"{device_id}_alarm"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="EPEVER",
            model="Regolatore solare serie Tracer",
            name=f"EPEVER {controller['name']}",
        )

    @property
    def is_on(self):
        return controller_alarm(self.coordinator, self.slave).state

    @property
    def available(self):
        return self.is_on is not None

    @property
    def extra_state_attributes(self):
        return controller_alarm(self.coordinator, self.slave).attributes()


class EpeverPlantAlarm(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_name = "Allarme Generale Impianto"

    def __init__(self, coordinator, bus_id):
        super().__init__(coordinator)
        self.controllers = tuple((int(c["slave"]), c["name"]) for c in coordinator.controllers)
        device_id = f"{bus_id}_total"
        self._attr_unique_id = f"{device_id}_alarm"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="EPEVER",
            model="Dispositivo virtuale (aggregazione)",
            name="EPEVER Produzione Totale",
        )

    def _reports(self):
        return [
            (f"{name} (ID {slave})", controller_alarm(self.coordinator, slave))
            for slave, name in self.controllers
        ]

    @property
    def is_on(self):
        return plant_alarm([report for _, report in self._reports()])

    @property
    def available(self):
        return self.is_on is not None

    @property
    def extra_state_attributes(self):
        reports = self._reports()
        return {
            "regolatori_in_allarme": [name for name, report in reports if report.state is True],
            "regolatori_non_disponibili": [name for name, report in reports if report.state is None],
            "regolatori_dati_incompleti": [name for name, report in reports if report.unknown],
            "anomalie": {name: list(report.faults) for name, report in reports if report.faults},
        }
