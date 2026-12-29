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
            "homeassistant.const": module("homeassistant.const", EntityCategory=categories,
                                          Platform=types.SimpleNamespace(SENSOR="sensor")),
            "homeassistant.helpers": module("homeassistant.helpers", __path__=[], entity_registry=er),
            er.__name__: er,
            "homeassistant.helpers.device_registry": module("homeassistant.helpers.device_registry", DeviceInfo=dict),
            "homeassistant.helpers.update_coordinator": module("homeassistant.helpers.update_coordinator",
                                                                 CoordinatorEntity=FakeCoordinatorEntity),
            "homeassistant.components": module("homeassistant.components", __path__=[]),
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

    async def test_thirteen_enabled_per_device_and_status_values(self):
        coordinator = types.SimpleNamespace(
            controllers=self.entry.options["controllers"], last_update_success=True,
            data={1: {"battery_status": 0, "charging_status": 9}, 2: {}})
        self.entry.runtime_data = coordinator
        entities = []
        await self.sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        self.assertEqual(len(entities), 30)
        active = [e for e in entities if getattr(e, "_attr_entity_registry_enabled_default", True)]
        self.assertEqual(len(active), 26)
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
