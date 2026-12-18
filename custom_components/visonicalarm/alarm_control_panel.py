"""Interfaces with the Visonic Alarm control panel."""
import asyncio

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_CODE_ARM_REQUIRED, CONF_NO_PIN_REQUIRED, CONF_USER_CODE, DOMAIN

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


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the alarm control panel."""
    async_add_entities([VisonicAlarm(entry.runtime_data)])


class VisonicAlarm(CoordinatorEntity, AlarmControlPanelEntity):
    """Representation of a Visonic Alarm control panel."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = (AlarmControlPanelEntityFeature.ARM_HOME
                                | AlarmControlPanelEntityFeature.ARM_AWAY)

    def __init__(self, coordinator):
        super().__init__(coordinator)
        system = coordinator.system
        entry = coordinator.config_entry
        self._system = system
        self._code = entry.data[CONF_USER_CODE]
        self._no_pin_required = entry.options.get(CONF_NO_PIN_REQUIRED, False)
        self._attr_code_format = None if self._no_pin_required else CodeFormat.NUMBER
        self._attr_code_arm_required = (not self._no_pin_required
                                        and entry.options.get(CONF_CODE_ARM_REQUIRED, False))
        self._attr_unique_id = system.serial_number
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, system.serial_number)},
            name=entry.title,
            manufacturer='Visonic',
            model=system.model,
            serial_number=system.serial_number,
        )

    @property
    def alarm_state(self):
        return STATE_MAP.get(self._system.state)

    @property
    def changed_by(self):
        return self.coordinator.changed_by

    @property
    def extra_state_attributes(self):
        return {
            'ready': self._system.ready,
            'connected': self._system.connected,
            'alarm': self._system.alarm,
            'changed_timestamp': self.coordinator.changed_timestamp,
        }

    def _check_code(self, code):
        if code != self._code:
            raise ServiceValidationError('Wrong alarm code.')

    def _check_ready(self):
        if not self._system.ready:
            raise HomeAssistantError('The alarm system is not ready. '
                                     'Maybe there are doors or windows open?')

    async def _send(self, command):
        await self.hass.async_add_executor_job(command)
        # Give the panel a moment to change state, then read it.
        await asyncio.sleep(1)
        await self.coordinator.async_refresh()

    async def async_alarm_disarm(self, code=None):
        if not self._no_pin_required:
            self._check_code(code)
        await self._send(self._system.disarm)

    async def async_alarm_arm_home(self, code=None):
        if self._attr_code_arm_required:
            self._check_code(code)
        self._check_ready()
        await self._send(self._system.arm_home)

    async def async_alarm_arm_away(self, code=None):
        if self._attr_code_arm_required:
            self._check_code(code)
        self._check_ready()
        await self._send(self._system.arm_away)
