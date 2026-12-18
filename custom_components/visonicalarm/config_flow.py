"""Config flow for the Visonic Alarm integration."""
import logging
from uuid import uuid4

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_VERIFY_SSL
from homeassistant.core import callback

from . import create_system
from .const import (
    CONF_APP_ID,
    CONF_CODE_ARM_REQUIRED,
    CONF_EVENT_HOUR_OFFSET,
    CONF_NO_PIN_REQUIRED,
    CONF_PANEL_ID,
    CONF_PARTITION,
    CONF_USER_CODE,
    CONF_USER_EMAIL,
    CONF_USER_PASSWORD,
    DEFAULT_NAME,
    DEFAULT_PARTITION,
    DOMAIN,
    OPTION_KEYS,
)

_LOGGER = logging.getLogger(__name__)


class VisonicAlarmConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a Visonic alarm system."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_PANEL_ID])
            self._abort_if_unique_id_configured()
            try:
                await self.hass.async_add_executor_job(create_system(user_input).connect)
            except Exception:
                _LOGGER.exception('Could not connect to the Visonic API server')
                errors['base'] = 'cannot_connect'
            else:
                return self.async_create_entry(title=DEFAULT_NAME, data=user_input)

        schema = vol.Schema({
            vol.Required(CONF_HOST): str,
            vol.Required(CONF_PANEL_ID): str,
            vol.Required(CONF_USER_CODE): str,
            vol.Required(CONF_USER_EMAIL): str,
            vol.Required(CONF_USER_PASSWORD): str,
            vol.Required(CONF_APP_ID, default=str(uuid4())): str,
            vol.Required(CONF_PARTITION, default=DEFAULT_PARTITION): str,
        })
        return self.async_show_form(
            step_id='user',
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_import(self, import_data):
        """Import the YAML configuration."""
        await self.async_set_unique_id(import_data[CONF_PANEL_ID])
        self._abort_if_unique_id_configured()
        data = {k: v for k, v in import_data.items()
                if k not in OPTION_KEYS and k != CONF_NAME}
        options = {k: import_data[k] for k in OPTION_KEYS}
        return self.async_create_entry(
            title=import_data[CONF_NAME], data=data, options=options)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return VisonicAlarmOptionsFlow()


class VisonicAlarmOptionsFlow(OptionsFlow):
    """Change how codes are checked and the event log time offset."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        options = self.config_entry.options
        return self.async_show_form(step_id='init', data_schema=vol.Schema({
            vol.Required(CONF_NO_PIN_REQUIRED,
                         default=options.get(CONF_NO_PIN_REQUIRED, False)): bool,
            vol.Required(CONF_CODE_ARM_REQUIRED,
                         default=options.get(CONF_CODE_ARM_REQUIRED, False)): bool,
            vol.Required(CONF_EVENT_HOUR_OFFSET,
                         default=options.get(CONF_EVENT_HOUR_OFFSET, 0)):
                vol.All(vol.Coerce(int), vol.Range(min=-24, max=24)),
            vol.Required(CONF_VERIFY_SSL,
                         default=options.get(CONF_VERIFY_SSL, True)): bool,
        }))
