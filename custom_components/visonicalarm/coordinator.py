"""Polls the Visonic API server."""
import logging

from homeassistant.helpers.update_coordinator import (
    TimestampDataUpdateCoordinator,
    UpdateFailed,
)

from .const import CONF_EVENT_HOUR_OFFSET, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

# Panel states after which the event log is read to find who changed the state.
EVENT_STATES = ('AWAY', 'HOME', 'DISARM')


class VisonicCoordinator(TimestampDataUpdateCoordinator[None]):
    """Keeps the alarm system's status and devices up to date."""

    def __init__(self, hass, entry, system):
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN,
                         update_interval=SCAN_INTERVAL)
        self.system = system
        self.changed_by = None
        self.changed_timestamp = None
        self._last_state = None

    async def _async_update_data(self):
        try:
            await self.hass.async_add_executor_job(self._update)
        except Exception as err:
            raise UpdateFailed(f'Update failed: {err}') from err

    def _update(self):
        # The library does not report an expired session, so any failure is
        # treated as one: log in again and retry once.
        try:
            self._refresh()
        except Exception as ex:
            _LOGGER.debug('Update failed, logging in again: %s', ex)
            self.system.connect()
            self._refresh()

        state = self.system.state
        if state != self._last_state and state in EVENT_STATES:
            self._update_last_event()
        self._last_state = state

    def _refresh(self):
        self.system.update_status()
        self.system.update_devices()

    def _update_last_event(self):
        try:
            event = self.system.get_last_event(
                timestamp_hour_offset=self.config_entry.options.get(CONF_EVENT_HOUR_OFFSET, 0))
        except Exception as ex:
            _LOGGER.warning('Could not read the event log: %s', ex)
            return
        if event:
            self.changed_by = event['user']
            self.changed_timestamp = event['timestamp']
