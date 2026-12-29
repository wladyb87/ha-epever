"""EPEVER integration setup and reload."""
from homeassistant.const import Platform

from .const import DOMAIN
from .coordinator import EpeverCoordinator

PLATFORMS = [Platform.SENSOR]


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
    from .const import CONF_CONTROLLERS

    controllers = entry.options.get(CONF_CONTROLLERS, entry.data[CONF_CONTROLLERS])
    configured = {(DOMAIN, f"{entry.entry_id}_slave_{int(c['slave'])}") for c in controllers}
    return not bool(device.identifiers & configured)
