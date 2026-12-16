"""
Support for Visonic Alarm components.

"""
import logging
import threading
from datetime import timedelta
from datetime import datetime

import voluptuous as vol

from homeassistant.const import (CONF_HOST, CONF_NAME)
from homeassistant.exceptions import PlatformNotReady
from homeassistant.helpers import discovery
from homeassistant.helpers.entity import Entity
from homeassistant.util import Throttle
import homeassistant.helpers.config_validation as cv

REQUIREMENTS = ['git+https://github.com/ansi4/VisonicAlarm2@f261e04533c35558606ca3ff66b01b87ed74f821#visonicalarm2==3.3.7.dev1', 'python-dateutil==2.7.3']

_LOGGER = logging.getLogger(__name__)

CONF_NO_PIN_REQUIRED = 'no_pin_required'
CONF_CODE_ARM_REQUIRED = 'code_arm_required'
CONF_USER_CODE = 'user_code'
CONF_APP_ID = 'app_id'
CONF_USER_EMAIL = 'user_email'
CONF_USER_PASSWORD = 'user_password'
CONF_PANEL_ID = 'panel_id'
CONF_PARTITION = 'partition'
CONF_EVENT_HOUR_OFFSET = 'event_hour_offset'

STATE_ATTR_SYSTEM_NAME = 'system_name'
STATE_ATTR_SYSTEM_SERIAL_NUMBER = 'serial_number'
STATE_ATTR_SYSTEM_MODEL = 'model'
STATE_ATTR_SYSTEM_READY = 'ready'
STATE_ATTR_SYSTEM_ACTIVE = 'active'
STATE_ATTR_SYSTEM_CONNECTED = 'connected'

DEFAULT_NAME = 'Visonic Alarm'
DEFAULT_PARTITION = 'ALL'

DOMAIN = 'visonicalarm'

HUB = None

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


def setup(hass, config):
    """ Setup the Visonic Alarm component."""
    from visonic import alarm as visonicalarm
    global HUB
    HUB = VisonicAlarmHub(config[DOMAIN], visonicalarm)

    # Load the supported platforms. They connect on their first update and
    # retry setup if the Visonic server is unreachable.
    for component in ('sensor', 'alarm_control_panel'):
        discovery.load_platform(hass, component, DOMAIN, {}, config)

    return True


class VisonicAlarmHub(Entity):
    """ A Visonic Alarm hub wrapper class. """

    def __init__(self, domain_config, visonicalarm):
        """ Initialize the Visonic Alarm hub. """

        self.config = domain_config
        self._visonicalarm = visonicalarm
        self._last_update = None
        self._needs_connect = True

        self._lock = threading.Lock()

        self.alarm = visonicalarm.System(domain_config[CONF_HOST],
                                         domain_config[CONF_APP_ID],
                                         domain_config[CONF_USER_CODE],
                                         domain_config[CONF_USER_EMAIL],
                                         domain_config[CONF_USER_PASSWORD],
                                         domain_config[CONF_PANEL_ID],
                                         domain_config[CONF_PARTITION])

    @property
    def last_update(self):
        """ Return the last update timestamp. """
        return self._last_update

    def first_update(self):
        """ Fetch data for platform setup. Raise PlatformNotReady until it
        arrives, so Home Assistant retries the setup later. """
        try:
            self.update()
        except Exception as ex:
            raise PlatformNotReady(f'Unable to reach Visonic server: {ex}') from ex
        # Another platform may hold the throttle and still be fetching.
        if self._last_update is None:
            raise PlatformNotReady('Waiting for the first Visonic update')

    @Throttle(timedelta(seconds=10))
    def update(self):
        """ Update all alarm statuses. """
        try:
            if self._needs_connect:
                self.alarm.connect()
                self._needs_connect = False

            self.alarm.update_status()
            #self.alarm.update_alarms()
            #self.alarm.update_troubles()
            #self.alarm.update_alerts()
            self.alarm.update_devices()

            self._last_update = datetime.now()
        except Exception as ex:
            # Log in again on the next update; the session may have expired.
            self._needs_connect = True
            _LOGGER.error('Update failed: %s', ex)
            raise

    @property
    def name(self):
        """ Return the name of the hub."""
        return "Visonic Alarm Hub"
