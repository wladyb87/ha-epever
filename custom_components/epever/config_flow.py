"""Configure an RS485 bus and add slave devices via Home Assistant UI."""
from __future__ import annotations

import os

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_BAUDRATE, CONF_CONTROLLERS, CONF_PORT, CONF_TIMEOUT, CONTROLLER_NAMES,
    DEFAULT_BAUDRATE, DEFAULT_PORT, DEFAULT_TIMEOUT, DOMAIN,
)
from .modbus_rtu import ModbusError, SerialPortError, probe
from .poller import normalize_slave_id


def _slave_selector():
    """Use a numeric text input rather than a range slider."""
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=1, max=247, step=1, mode=selector.NumberSelectorMode.BOX,
    ))


class EpeverConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    async def async_step_user(self, user_input=None):
        errors = {}
        values = {CONF_PORT: DEFAULT_PORT, CONF_BAUDRATE: DEFAULT_BAUDRATE,
                  CONF_TIMEOUT: DEFAULT_TIMEOUT, "slave": 1, CONF_NAME: CONTROLLER_NAMES[1]}
        if user_input is not None:
            values.update(user_input)
            port = values[CONF_PORT].strip()
            name = values[CONF_NAME].strip()
            try:
                values["slave"] = normalize_slave_id(values["slave"])
            except (TypeError, ValueError):
                errors["slave"] = "invalid_slave"
            if not port:
                errors[CONF_PORT] = "empty_port"
            if not name:
                errors[CONF_NAME] = "empty_name"
            if not errors:
                unique_port = await self.hass.async_add_executor_job(os.path.realpath, port)
                await self.async_set_unique_id(unique_port, raise_on_progress=True)
                self._abort_if_unique_id_configured()
                try:
                    await self.hass.async_add_executor_job(
                        probe, port, values[CONF_BAUDRATE], values[CONF_TIMEOUT], values["slave"]
                    )
                except SerialPortError:
                    errors["base"] = "serial_error"
                except (ModbusError, OSError):
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=f"EPEVER ({port})",
                        data={
                            CONF_PORT: port,
                            CONF_BAUDRATE: values[CONF_BAUDRATE],
                            CONF_TIMEOUT: values[CONF_TIMEOUT],
                            CONF_CONTROLLERS: [{"slave": values["slave"], "name": name}],
                        },
                    )

        schema = vol.Schema({
            vol.Required(CONF_PORT, default=values[CONF_PORT]): str,
            vol.Required(CONF_BAUDRATE, default=values[CONF_BAUDRATE]): vol.In(
                [9600, 19200, 38400, 57600, 115200]
            ),
            vol.Required(CONF_TIMEOUT, default=values[CONF_TIMEOUT]): vol.All(vol.Coerce(int), vol.Range(min=1, max=10)),
            vol.Required("slave", default=values["slave"]): _slave_selector(),
            vol.Required(CONF_NAME, default=values[CONF_NAME]): str,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return EpeverOptionsFlow()


class EpeverOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        current = list(self.config_entry.options.get(
            CONF_CONTROLLERS, self.config_entry.data[CONF_CONTROLLERS]))
        existing = ", ".join(f"{c['name']} (ID {c['slave']})" for c in current)
        used = {int(c["slave"]) for c in current}
        next_slave = next((i for i in range(1, 248) if i not in used), int(current[0]["slave"]))
        values = {"operation": "add_update", "slave": next_slave,
                  CONF_NAME: CONTROLLER_NAMES.get(next_slave, f"Regolatore {next_slave}")}
        errors = {}
        if user_input is not None:
            values.update(user_input)
            try:
                slave = normalize_slave_id(values["slave"])
            except (TypeError, ValueError):
                errors["slave"] = "invalid_slave"
            else:
                values["slave"] = slave
                updated = [c for c in current if int(c["slave"]) != slave]
                if values["operation"] == "remove":
                    if slave not in used:
                        errors["base"] = "unknown_slave"
                    elif not updated:
                        errors["base"] = "last_controller"
                else:
                    name = values[CONF_NAME].strip()
                    if not name:
                        errors[CONF_NAME] = "empty_name"
                    else:
                        updated.append({"slave": slave, "name": name})
                if not errors:
                    updated.sort(key=lambda c: int(c["slave"]))
                    return self.async_create_entry(title="", data={
                        **self.config_entry.options, CONF_CONTROLLERS: updated
                    })
        schema = vol.Schema({
            vol.Required("operation", default=values["operation"]): vol.In({
                "add_update": "Aggiungi / aggiorna",
                "remove": "Rimuovi",
            }),
            vol.Required("slave", default=values["slave"]): _slave_selector(),
            vol.Optional(CONF_NAME, default=values[CONF_NAME]): str,
        })
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors,
                                    description_placeholders={"existing": existing})
