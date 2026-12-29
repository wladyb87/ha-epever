"""Home Assistant coordinator for one EPEVER RS485 bus."""
from datetime import timedelta
import logging

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_BAUDRATE, CONF_CONTROLLERS, CONF_PORT, CONF_TIMEOUT, DEFAULT_SCAN_INTERVAL
from .modbus_rtu import ModbusError
from .poller import EpeverPoller

_LOGGER = logging.getLogger(__name__)


class EpeverCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.controllers = entry.options.get(CONF_CONTROLLERS, entry.data[CONF_CONTROLLERS])
        self.poller = EpeverPoller(entry.data[CONF_PORT], entry.data[CONF_BAUDRATE],
                                  entry.data[CONF_TIMEOUT], self.controllers)
        super().__init__(hass, _LOGGER, config_entry=entry,
                         name=f"EPEVER {entry.data[CONF_PORT]}",
                         update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL))

    async def _async_update_data(self):
        try:
            return await self.hass.async_add_executor_job(self.poller.read)
        except (ModbusError, OSError) as err:
            raise UpdateFailed(str(err)) from err
