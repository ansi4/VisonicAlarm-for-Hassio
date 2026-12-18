"""Support for Visonic/Bentel/Tyco alarm systems."""
import voluptuous as vol
from visonic.alarm import System

from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_VERIFY_SSL, Platform
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, issue_registry as ir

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
)
from .coordinator import VisonicCoordinator

PLATFORMS = [Platform.ALARM_CONTROL_PANEL, Platform.BINARY_SENSOR]

# Kept only to import an existing YAML configuration into the UI.
CONFIG_SCHEMA = vol.Schema({
    DOMAIN: vol.Schema({
        vol.Required(CONF_HOST): cv.string,
        vol.Required(CONF_APP_ID): cv.string,
        vol.Required(CONF_USER_CODE): cv.string,
        vol.Required(CONF_USER_EMAIL): cv.string,
        vol.Required(CONF_USER_PASSWORD): cv.string,
        vol.Required(CONF_PANEL_ID): cv.string,
        vol.Optional(CONF_PARTITION, default=DEFAULT_PARTITION): cv.string,
        vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
        vol.Optional(CONF_NO_PIN_REQUIRED, default=False): cv.boolean,
        vol.Optional(CONF_CODE_ARM_REQUIRED, default=False): cv.boolean,
        vol.Optional(CONF_EVENT_HOUR_OFFSET, default=0): vol.All(vol.Coerce(int), vol.Range(min=-24, max=24)),
    }),
}, extra=vol.ALLOW_EXTRA)


async def async_setup(hass, config):
    """Import a YAML configuration, if there is one."""
    if DOMAIN in config:
        hass.async_create_task(hass.config_entries.flow.async_init(
            DOMAIN, context={'source': SOURCE_IMPORT}, data=config[DOMAIN]))
        ir.async_create_issue(
            hass, HOMEASSISTANT_DOMAIN, f'deprecated_yaml_{DOMAIN}',
            is_fixable=False, issue_domain=DOMAIN,
            severity=ir.IssueSeverity.WARNING,
            translation_key='deprecated_yaml',
            translation_placeholders={'domain': DOMAIN, 'integration_title': DEFAULT_NAME},
        )
    return True


def create_system(data, verify_ssl=True):
    """Create the library's alarm system object from config entry data."""
    return System(data[CONF_HOST], data[CONF_APP_ID], data[CONF_USER_CODE],
                  data[CONF_USER_EMAIL], data[CONF_USER_PASSWORD],
                  data[CONF_PANEL_ID], data[CONF_PARTITION], verify_ssl)


async def async_setup_entry(hass, entry):
    """Set up Visonic Alarm from a config entry."""
    system = create_system(entry.data, entry.options.get(CONF_VERIFY_SSL, True))
    try:
        await hass.async_add_executor_job(system.connect)
    except Exception as err:
        raise ConfigEntryNotReady(f'Could not connect: {err}') from err

    coordinator = VisonicCoordinator(hass, entry, system)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass, entry):
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)
