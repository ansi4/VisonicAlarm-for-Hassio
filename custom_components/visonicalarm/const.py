"""Constants for the Visonic Alarm integration."""
from datetime import timedelta

DOMAIN = 'visonicalarm'

CONF_APP_ID = 'app_id'
CONF_USER_CODE = 'user_code'
CONF_USER_EMAIL = 'user_email'
CONF_USER_PASSWORD = 'user_password'
CONF_PANEL_ID = 'panel_id'
CONF_PARTITION = 'partition'
CONF_NO_PIN_REQUIRED = 'no_pin_required'
CONF_CODE_ARM_REQUIRED = 'code_arm_required'
CONF_EVENT_HOUR_OFFSET = 'event_hour_offset'

# Settings that live in the config entry's options rather than its data.
OPTION_KEYS = (CONF_NO_PIN_REQUIRED, CONF_CODE_ARM_REQUIRED, CONF_EVENT_HOUR_OFFSET)

DEFAULT_NAME = 'Visonic Alarm'
DEFAULT_PARTITION = 'ALL'

SCAN_INTERVAL = timedelta(seconds=10)
