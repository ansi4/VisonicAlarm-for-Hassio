"""
Interfaces with the Visonic Alarm control panel.
"""

import logging
from time import sleep
from datetime import timedelta

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from . import CONF_EVENT_HOUR_OFFSET, CONF_NO_PIN_REQUIRED, CONF_CODE_ARM_REQUIRED, CONF_USER_CODE, HUB as hub

_LOGGER = logging.getLogger(__name__)

ATTR_SYSTEM_SERIAL_NUMBER = 'serial_number'
ATTR_SYSTEM_MODEL = 'model'
ATTR_SYSTEM_READY = 'ready'
ATTR_SYSTEM_CONNECTED = 'connected'
ATTR_SYSTEM_LAST_UPDATE = 'last_update'
ATTR_CHANGED_TIMESTAMP = 'changed_timestamp'
ATTR_ALARMS = 'alarm'

SCAN_INTERVAL = timedelta(seconds=10)

# Panel states reported by the library, mapped to Home Assistant states.
STATE_MAP = {
    'AWAY': AlarmControlPanelState.ARMED_AWAY,
    'HOME': AlarmControlPanelState.ARMED_HOME,
    'DISARM': AlarmControlPanelState.DISARMED,
    'ARMING': AlarmControlPanelState.ARMING,
    'DISARMING': AlarmControlPanelState.DISARMING,
    'ENTRYDELAY': AlarmControlPanelState.PENDING,
    'ALARM': AlarmControlPanelState.TRIGGERED,
}

# States after which the event log is read to find who changed the state.
EVENT_STATES = (
    AlarmControlPanelState.ARMED_AWAY,
    AlarmControlPanelState.ARMED_HOME,
    AlarmControlPanelState.DISARMED,
)


def setup_platform(hass, config, add_devices, discovery_info=None):
    """ Set up the Visonic Alarm platform. """
    hub.first_update()
    add_devices([VisonicAlarm()], True)


class VisonicAlarm(AlarmControlPanelEntity):
    """ Representation of a Visonic Alarm control panel. """

    _attr_name = 'Visonic Alarm'
    _attr_supported_features = (AlarmControlPanelEntityFeature.ARM_HOME
                                | AlarmControlPanelEntityFeature.ARM_AWAY)

    def __init__(self):
        """ Initialize the Visonic Alarm panel. """
        self._code = hub.config.get(CONF_USER_CODE)
        self._no_pin_required = hub.config.get(CONF_NO_PIN_REQUIRED)
        self._event_hour_offset = hub.config.get(CONF_EVENT_HOUR_OFFSET)
        self._changed_timestamp = None
        self._attr_unique_id = hub.alarm.serial_number
        self._attr_code_format = None if self._no_pin_required else CodeFormat.NUMBER
        self._attr_code_arm_required = (not self._no_pin_required
                                        and hub.config.get(CONF_CODE_ARM_REQUIRED))

    @property
    def extra_state_attributes(self):
        """ Return the state attributes of the alarm system. """
        return {
            ATTR_SYSTEM_SERIAL_NUMBER: hub.alarm.serial_number,
            ATTR_SYSTEM_MODEL: hub.alarm.model,
            ATTR_SYSTEM_READY: hub.alarm.ready,
            ATTR_SYSTEM_CONNECTED: hub.alarm.connected,
            ATTR_SYSTEM_LAST_UPDATE: hub.last_update,
            ATTR_CHANGED_TIMESTAMP: self._changed_timestamp,
            ATTR_ALARMS: hub.alarm.alarm,
        }

    @property
    def icon(self):
        """ Return icon """
        if self._attr_alarm_state == AlarmControlPanelState.ARMED_AWAY:
            return 'mdi:shield-lock'
        elif self._attr_alarm_state == AlarmControlPanelState.ARMED_HOME:
            return 'mdi:shield-home'
        elif self._attr_alarm_state == AlarmControlPanelState.DISARMED:
            return 'mdi:shield-check'
        elif self._attr_alarm_state == AlarmControlPanelState.ARMING:
            return 'mdi:shield-outline'
        else:
            return 'hass:bell-ring'

    def update(self, force=False):
        """ Update alarm status. """
        hub.update(no_throttle=force)
        status = hub.alarm.state
        new_state = STATE_MAP.get(status)
        if new_state is None and status:
            try:
                new_state = AlarmControlPanelState(status.lower())
            except ValueError:
                _LOGGER.debug('Unknown panel state: %s', status)

        if new_state != self._attr_alarm_state and new_state in EVENT_STATES:
            self._update_last_event()
        self._attr_alarm_state = new_state

    def _update_last_event(self):
        """ Read the user and time of the last state change from the event log. """
        try:
            last_event = hub.alarm.get_last_event(
                timestamp_hour_offset=self._event_hour_offset)
        except Exception as ex:
            _LOGGER.warning('Could not read the event log: %s', ex)
            return
        if last_event:
            self._attr_changed_by = last_event['user']
            self._changed_timestamp = last_event['timestamp']

    def _check_code(self, code):
        if code != self._code:
            raise ServiceValidationError('Wrong alarm code.')

    def _check_ready(self):
        if not hub.alarm.ready:
            raise HomeAssistantError('The alarm system is not ready. '
                                     'Maybe there are doors or windows open?')

    def _refresh(self):
        # Give the panel a moment to change state, then read it.
        sleep(1)
        self.update(force=True)

    def alarm_disarm(self, code=None):
        """ Send disarm command. """
        if not self._no_pin_required:
            self._check_code(code)
        hub.alarm.disarm()
        self._refresh()

    def alarm_arm_home(self, code=None):
        """ Send arm home command. """
        if self._attr_code_arm_required:
            self._check_code(code)
        self._check_ready()
        hub.alarm.arm_home()
        self._refresh()

    def alarm_arm_away(self, code=None):
        """ Send arm away command. """
        if self._attr_code_arm_required:
            self._check_code(code)
        self._check_ready()
        hub.alarm.arm_away()
        self._refresh()
