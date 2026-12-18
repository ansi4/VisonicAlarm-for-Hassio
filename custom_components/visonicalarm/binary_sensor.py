"""Door/window contacts and motion detectors of a Visonic alarm system."""
from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up one entity per contact and motion detector."""
    coordinator = entry.runtime_data
    entities = []
    for device in coordinator.system.devices:
        subtype = device.subtype or ''
        if 'CONTACT' in subtype:
            entities.append(VisonicContact(coordinator, device))
        elif 'MOTION' in subtype or 'CURTAIN' in subtype:
            entities.append(VisonicZoneArmed(coordinator, device))
    async_add_entities(entities)


class VisonicDeviceEntity(CoordinatorEntity, BinarySensorEntity):
    """A detector, shown as its own device under the alarm panel."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, device):
        super().__init__(coordinator)
        serial = coordinator.system.serial_number
        self._device_id = device.id
        self._attr_unique_id = f'{serial}_{device.id}'
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._attr_unique_id)},
            name=device.name,
            manufacturer='Visonic',
            model=device.subtype,
            via_device=(DOMAIN, serial),
        )
        self._attr_extra_state_attributes = {
            'zone': device.zone,
            'device_type': device.device_type,
        }

    @property
    def _device(self):
        # The library rebuilds its device list on every update.
        return self.coordinator.system.get_device_by_id(self._device_id)

    @property
    def available(self):
        return super().available and self._device is not None


class VisonicContact(VisonicDeviceEntity):
    """A door or window contact."""

    _attr_name = None
    _attr_device_class = BinarySensorDeviceClass.OPENING

    @property
    def is_on(self):
        return self._device.state == 'opened'


class VisonicZoneArmed(VisonicDeviceEntity):
    """Whether a motion detector's zone is armed.

    The API does not report motion, only the panel state, so this is worked
    out from the panel state and the detector's zone type.
    """

    _attr_translation_key = 'zone_armed'

    @property
    def is_on(self):
        panel_state = self.coordinator.system.state
        zone = self._device.zone or ''
        if panel_state in ('DISARM', 'ARMING'):
            return '24H' in zone
        if panel_state == 'HOME':
            return 'INTERIOR' not in zone
        if panel_state in ('AWAY', 'DISARMING'):
            return True
        return None
