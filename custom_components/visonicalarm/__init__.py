"""Support for Visonic/Bentel/Tyco alarm systems."""
import asyncio
from datetime import timedelta

import voluptuous as vol
from visonic.alarm import System

from homeassistant.components import persistent_notification
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_VERIFY_SSL, Platform
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util.ssl import get_default_context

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

# How often to test the server's certificate while SSL checks are off.
CERTIFICATE_CHECK_INTERVAL = timedelta(hours=1)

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
    verify_ssl = entry.options.get(CONF_VERIFY_SSL, True)
    _update_ssl_notification(hass, entry, verify_ssl)
    system = create_system(entry.data, verify_ssl)
    try:
        await hass.async_add_executor_job(system.connect)
    except Exception as err:
        raise ConfigEntryNotReady(f'Could not connect: {err}') from err

    coordinator = VisonicCoordinator(hass, entry, system)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    if not verify_ssl:
        _start_certificate_checks(hass, entry)
    return True


def _start_certificate_checks(hass, entry):
    """Test the server's certificate now and every hour. Once it's valid,
    say that the SSL check can be turned back on, and stop testing."""
    stop = None

    async def check(_now=None):
        if not await _async_certificate_valid(entry.data[CONF_HOST]):
            return
        stop()
        _update_ssl_notification(hass, entry, False, certificate_valid=True)

    stop = async_track_time_interval(hass, check, CERTIFICATE_CHECK_INTERVAL)
    entry.async_on_unload(stop)
    entry.async_create_background_task(hass, check(), 'visonicalarm certificate check')


async def _async_certificate_valid(host):
    """Return True if the server's HTTPS certificate passes verification."""
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, 443, ssl=get_default_context()), 10)
    except OSError:  # Includes certificate errors and timeouts.
        return False
    writer.close()
    return True


def _update_ssl_notification(hass, entry, verify_ssl, certificate_valid=False):
    """Show a notification while SSL certificate checks are off."""
    notification_id = f'{DOMAIN}_ssl_off_{entry.entry_id}'
    if verify_ssl:
        persistent_notification.async_dismiss(hass, notification_id)
    elif certificate_valid:
        persistent_notification.async_create(
            hass,
            'The Visonic server\'s SSL certificate is valid again. Turn '
            '"Verify the server\'s SSL certificate" back on in the '
            'integration\'s options.',
            title=f'{entry.title}: SSL check can be turned back on',
            notification_id=notification_id,
        )
    else:
        persistent_notification.async_create(
            hass,
            'SSL certificate checks are off, so your Visonic login and alarm '
            'code could be intercepted. Turn "Verify the server\'s SSL '
            'certificate" back on in the integration\'s options once your '
            'provider fixes its certificate.',
            title=f'{entry.title}: SSL check off',
            notification_id=notification_id,
        )


async def async_remove_entry(hass, entry):
    """Clear the SSL notification when the integration is removed."""
    _update_ssl_notification(hass, entry, True)


async def async_unload_entry(hass, entry):
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)
