"""Configuration depuis l'interface."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from . import create_client
from .api import OkofenError
from .const import CONF_SYNC_CLOCK, DOMAIN, SENSORS

_LOGGER = logging.getLogger(__name__)

SCHEMA = vol.Schema({
    vol.Required(CONF_HOST, default="192.168.1.140"): str,
    vol.Required(CONF_PORT, default="80"): str,
    vol.Required(CONF_USERNAME): str,
    vol.Required(CONF_PASSWORD): TextSelector(
        TextSelectorConfig(type=TextSelectorType.PASSWORD)),
    vol.Required(CONF_SYNC_CLOCK, default=True): bool,
})


class OkofenConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_HOST])
            self._abort_if_unique_id_configured()
            try:
                await create_client(self.hass, user_input).read(
                    [var for var, _ in SENSORS.values()])
            except OkofenError as err:
                _LOGGER.debug(
                    "Impossible de se connecter à la chaudière %s:%s : %s",
                    user_input[CONF_HOST],
                    user_input[CONF_PORT],
                    err,
                    exc_info=True,
                )
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Chaudière Okofen", data=user_input)
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)
