"""Simulated HA registry and entity tests: no Home Assistant runtime needed."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "epever"


def module(name, **attributes):
    result = types.ModuleType(name)
    result.__dict__.update(attributes)
    return result


class FakeRegistry:
    def __init__(self):
        self.entries = {}

    def add(self, unique_id, disabled_by=None, config_entry_id="bus"):
        entry = types.SimpleNamespace(
            entity_id=f"sensor.{unique_id}", unique_id=unique_id,
            config_entry_id=config_entry_id, disabled_by=disabled_by)
        self.entries[entry.entity_id] = entry
        return entry

    def async_get_entity_id(self, domain, platform, unique_id):
        entity_id = f"{domain}.{unique_id}"
        return entity_id if entity_id in self.entries else None

    def async_get(self, entity_id):
        return self.entries.get(entity_id)

    def async_update_entity(self, entity_id, **kwargs):
        self.entries[entity_id].__dict__.update(kwargs)


class FakeCoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator


class FakeConfigFlow:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()

    def async_show_form(self, **kwargs):
        return {"type": "form", **kwargs}

    def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}


class UpgradeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.registry = FakeRegistry()
        self.entry = types.SimpleNamespace(
            version=1, minor_version=1, entry_id="bus",
            data={"controllers": [{"slave": 1, "name": "Parcheggio 1"}]},
            options={"controllers": [{"slave": 1, "name": "Parcheggio 1"},
                                      {"slave": 2, "name": "Tettoia"}]})
        self.hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(
            async_update_entry=lambda entry, **kwargs: entry.__dict__.update(kwargs)))
        namespace = "epever_upgrade_test"
        package = module(namespace, __path__=[str(ROOT)])
        categories = types.SimpleNamespace(DIAGNOSTIC="diagnostic")
        er = module("homeassistant.helpers.entity_registry", async_get=lambda _: self.registry,
                    RegistryEntryDisabler=types.SimpleNamespace(INTEGRATION="integration"))
        device_classes = types.SimpleNamespace(VOLTAGE="voltage", CURRENT="current", POWER="power",
                                               TEMPERATURE="temperature", ENERGY="energy")
        modules = {
            namespace: package,
            f"{namespace}.coordinator": module(f"{namespace}.coordinator", EpeverCoordinator=object),
            "homeassistant": module("homeassistant", __path__=[]),
            "homeassistant.const": module("homeassistant.const", EntityCategory=categories, CONF_NAME="name",
                                          Platform=types.SimpleNamespace(SENSOR="sensor", BINARY_SENSOR="binary_sensor")),
            "homeassistant.config_entries": module("homeassistant.config_entries", ConfigFlow=FakeConfigFlow,
                                                    OptionsFlow=FakeConfigFlow),
            "homeassistant.core": module("homeassistant.core", callback=lambda f: f),
            "homeassistant.helpers.selector": module("homeassistant.helpers.selector",
                                                       NumberSelector=lambda c: c,
                                                       NumberSelectorConfig=lambda **kwargs: kwargs,
                                                       NumberSelectorMode=types.SimpleNamespace(BOX="box")),
            "voluptuous": module("voluptuous", Schema=lambda d: d, Required=lambda key, **_: key,
                                  Optional=lambda key, **_: key, In=lambda x: x,
                                  All=lambda *a: a, Coerce=lambda v: v, Range=lambda **kw: kw),
            "homeassistant.helpers": module("homeassistant.helpers", __path__=[], entity_registry=er),
            er.__name__: er,
            "homeassistant.helpers.device_registry": module("homeassistant.helpers.device_registry", DeviceInfo=dict),
            "homeassistant.helpers.update_coordinator": module("homeassistant.helpers.update_coordinator",
                                                                 CoordinatorEntity=FakeCoordinatorEntity),
            "homeassistant.components": module("homeassistant.components", __path__=[]),
            "homeassistant.components.binary_sensor": module(
                "homeassistant.components.binary_sensor",
                BinarySensorDeviceClass=types.SimpleNamespace(PROBLEM="problem"),
                BinarySensorEntity=type("BinarySensorEntity", (), {})),
            "homeassistant.components.sensor": module("homeassistant.components.sensor",
                                                       SensorDeviceClass=device_classes,
                                                       SensorEntity=type("SensorEntity", (), {}),
                                                       SensorStateClass=str),
        }
        self.mocks = patch.dict(sys.modules, modules)
        self.mocks.start()
        self.addCleanup(self.mocks.stop)
        # Import using a normal package spec so the tested __init__.py executes.
        spec = importlib.util.spec_from_file_location(namespace, ROOT / "__init__.py",
                                                       submodule_search_locations=[str(ROOT)])
        self.integration = importlib.util.module_from_spec(spec)
        sys.modules[namespace] = self.integration
        spec.loader.exec_module(self.integration)
        self.sensor = importlib.import_module(namespace + ".sensor")
        self.binary = importlib.import_module(namespace + ".binary_sensor")
        self.config_flow = importlib.import_module(namespace + ".config_flow")

    async def test_box_selector_and_numeric_id_in_options(self):
        flow = self.config_flow.EpeverOptionsFlow()
        flow.config_entry = self.entry
        form = await flow.async_step_init()
        self.assertEqual(form["data_schema"]["slave"]["mode"], "box")
        self.assertEqual(form["data_schema"]["slave"]["step"], 1)
        result = await flow.async_step_init({"operation": "add_update", "slave": 3.0, "name": "Parcheggio 2"})
        self.assertEqual(result["type"], "create_entry")
        controllers = result["data"]["controllers"]
        self.assertEqual([x["slave"] for x in controllers], [1, 2, 3])
        self.assertIs(type(controllers[-1]["slave"]), int)
        invalid = await flow.async_step_init({"operation": "add_update", "slave": 3.5, "name": "Parcheggio 2"})
        self.assertEqual(invalid["errors"]["slave"], "invalid_slave")
        user_form = await self.config_flow.EpeverConfigFlow().async_step_user()
        self.assertEqual(user_form["data_schema"]["slave"]["mode"], "box")

    async def test_migration_only_disables_raw_for_its_entry(self):
        raw1 = self.registry.add("bus_slave_1_battery_status")
        raw2 = self.registry.add("bus_slave_1_charging_status", "user")
        raw3 = self.registry.add("bus_slave_2_charging_status")
        foreign = self.registry.add("bus_slave_2_battery_status", config_entry_id="another_bus")
        phase = self.registry.add("bus_slave_1_charge_phase")
        decoded = self.registry.add("bus_slave_1_battery_status_decoded")
        self.assertTrue(await self.integration.async_migrate_entry(self.hass, self.entry))
        self.assertEqual(self.entry.minor_version, 2)
        self.assertEqual(raw1.disabled_by, "integration")
        self.assertEqual(raw2.disabled_by, "user")
        self.assertEqual(raw3.disabled_by, "integration")
        self.assertIsNone(foreign.disabled_by)
        self.assertIsNone(decoded.disabled_by)
        self.assertIsNone(phase.disabled_by)
        self.assertEqual(raw1.entity_category, "diagnostic")
        self.assertEqual(len(self.registry.entries), 6)

    async def test_migration_is_once_only(self):
        raw = self.registry.add("bus_slave_1_battery_status")
        await self.integration.async_migrate_entry(self.hass, self.entry)
        raw.disabled_by = None  # The user has opted to re-enable this diagnostic.
        await self.integration.async_migrate_entry(self.hass, self.entry)
        self.assertIsNone(raw.disabled_by)

    async def test_virtual_device_with_four_physical_controllers(self):
        controllers = [{"slave": n, "name": f"Regolatore {n}"} for n in range(1, 5)]
        data = {
            n: {"pv_power": n*1000.0, "pv_current": n*10.0,
                "charge_power": n*900.0, "charge_current": n*20.0,
                "daily_energy": n*1.0, "monthly_energy": n*10.0,
                "yearly_energy": n*100.0, "total_energy": n*1000.0,
                "battery_voltage": 52.0 + n/10}
            for n in range(1, 5)
        }
        coordinator = types.SimpleNamespace(controllers=controllers, last_update_success=True, data=data)
        self.entry.runtime_data = coordinator
        entities = []
        await self.sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        self.assertEqual(len(entities), 73)
        virtual = {e.key: e for e in entities if isinstance(e, self.sensor.EpeverTotalSensor)}
        self.assertEqual(len(virtual), 9)
        self.assertEqual(len([e for e in entities if getattr(e, "_attr_entity_registry_enabled_default", True)]), 65)
        binary_entities = []
        await self.binary.async_setup_entry(self.hass, self.entry, binary_entities.extend)
        self.assertEqual(len(binary_entities), 5)
        self.assertEqual(len(entities) + len(binary_entities), 78)
        self.assertTrue(all(e._attr_device_info["identifiers"] == {("epever", "bus_total")} for e in virtual.values()))
        self.assertEqual(virtual["pv_power"].native_value, 10000.0)
        self.assertEqual(virtual["charge_power"].native_value, 9000.0)
        self.assertEqual(virtual["pv_current"].native_value, 100.0)
        self.assertEqual(virtual["charge_current"].native_value, 200.0)
        self.assertEqual(virtual["battery_voltage"].native_value, 52.25)
        for key, expected in (("daily_energy", 10), ("monthly_energy", 100), ("yearly_energy", 1000), ("total_energy", 10000)):
            self.assertEqual(virtual[key].native_value, expected)
            self.assertIsNone(getattr(virtual[key], "_attr_state_class", None))
        del data[4]["pv_power"]
        self.assertFalse(virtual["pv_power"].available)
        self.assertTrue(virtual["battery_voltage"].available)
        coordinator.last_update_success = False
        self.assertTrue(all(not e.available for e in virtual.values()))

    async def test_alarms_grouped_with_devices_and_tri_state(self):
        controllers = [{"slave": n, "name": f"Regolatore {n}"} for n in range(1, 5)]
        normal = {"battery_status": 0, "charging_status": 9}
        data = {n: dict(normal) for n in range(1, 5)}
        coordinator = types.SimpleNamespace(controllers=controllers, last_update_success=True, data=data)
        self.entry.runtime_data = coordinator
        entities, binaries = [], []
        await self.sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        await self.binary.async_setup_entry(self.hass, self.entry, binaries.extend)
        by_id = {entity._attr_unique_id: entity for entity in entities + binaries}
        total = by_id["bus_total_alarm"]
        first = by_id["bus_slave_1_alarm"]
        text = by_id["bus_slave_1_alarm_description"]
        self.assertEqual(first._attr_device_info["identifiers"], {("epever", "bus_slave_1")})
        self.assertEqual(total._attr_device_info["identifiers"], {("epever", "bus_total")})
        self.assertEqual(len(binaries), 5)
        self.assertEqual(total.is_on, False)
        self.assertEqual(first.is_on, False)
        self.assertEqual(text.native_value, "Normale")
        data[1] = {"battery_status": 0, "charging_status": 9 | 2 | (1 << 10)}
        data[2] = {}
        self.assertTrue(first.is_on)
        self.assertTrue(total.is_on)
        self.assertIn("Sovracorrente", text.native_value)
        self.assertIn("Regolatore 1 (ID 1)", total.extra_state_attributes["regolatori_in_allarme"])
        self.assertIn("Regolatore 2 (ID 2)", total.extra_state_attributes["regolatori_non_disponibili"])
        self.assertTrue(first.extra_state_attributes["guasto_modbus"])
        data[1] = dict(normal)
        self.assertFalse(first.is_on)
        self.assertIsNone(total.is_on)
        self.assertFalse(total.available)
        data[2] = dict(normal)
        self.assertFalse(total.is_on)
        coordinator.last_update_success = False
        self.assertFalse(first.available)
        self.assertFalse(text.available)
        self.assertFalse(total.available)

    async def test_thirteen_enabled_per_device_and_status_values(self):
        coordinator = types.SimpleNamespace(
            controllers=self.entry.options["controllers"], last_update_success=True,
            data={1: {"battery_status": 0, "charging_status": 9}, 2: {}})
        self.entry.runtime_data = coordinator
        entities = []
        await self.sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        self.assertEqual(len(entities), 41)
        active = [e for e in entities if getattr(e, "_attr_entity_registry_enabled_default", True)]
        self.assertEqual(len(active), 37)
        by_id = {e._attr_unique_id: e for e in entities}
        self.assertEqual(by_id["bus_slave_1_charge_phase"].native_value, "Boost")
        decoded = by_id["bus_slave_1_battery_status_decoded"]
        self.assertEqual(decoded.native_value, "Normale")
        self.assertEqual(decoded._attr_name, "Stato Batteria")
        for key in ("battery_status", "charging_status"):
            raw = by_id[f"bus_slave_1_{key}"]
            self.assertFalse(raw._attr_entity_registry_enabled_default)
            self.assertEqual(raw._attr_entity_category, "diagnostic")


if __name__ == "__main__":
    unittest.main()
