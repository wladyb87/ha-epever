"""EPEVER integration setup and reload."""
from homeassistant.const import EntityCategory, Platform
from homeassistant.helpers import entity_registry as er

from .const import CONF_CONTROLLERS, DOMAIN
from .coordinator import EpeverCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass, entry):
    coordinator = EpeverCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_reload_entry(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_config_entry_device(hass, entry, device):
    """Allow manual device-registry removal only if the slave is no longer configured."""
    controllers = entry.options.get(CONF_CONTROLLERS, entry.data[CONF_CONTROLLERS])
    configured = {(DOMAIN, f"{entry.entry_id}_slave_{int(c['slave'])}") for c in controllers}
    configured.add((DOMAIN, f"{entry.entry_id}_total"))
    return not bool(device.identifiers & configured)


async def async_migrate_entry(hass, entry):
    """Disable the two duplicate raw diagnostic entities once on upgrade.

    Do not delete anything, alter unique IDs or reset the configuration.
    The controller's polling still reads both registers, including when
    the raw diagnostic entities are disabled.
    """
    if entry.version != 1:
        return False

    if entry.minor_version < 2:
        registry = er.async_get(hass)
        controllers = entry.options.get(CONF_CONTROLLERS, entry.data[CONF_CONTROLLERS])
        for controller in controllers:
            device_id = f"{entry.entry_id}_slave_{int(controller['slave'])}"
            for key in ("battery_status", "charging_status"):
                unique_id = f"{device_id}_{key}"
                entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
                if entity_id is None:
                    continue
                registered = registry.async_get(entity_id)
                if registered is None or registered.config_entry_id != entry.entry_id:
                    continue
                changes = {"entity_category": EntityCategory.DIAGNOSTIC}
                if registered.disabled_by is None:
                    changes["disabled_by"] = er.RegistryEntryDisabler.INTEGRATION
                registry.async_update_entity(entity_id, **changes)
        hass.config_entries.async_update_entry(entry, minor_version=2)

    return True
