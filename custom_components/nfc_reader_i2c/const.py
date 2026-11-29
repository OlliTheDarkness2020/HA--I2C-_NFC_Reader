"""Constants for the NFC Reader (I2C) integration."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

DOMAIN: Final = "nfc_reader_i2c"
NAME: Final = "NFC Reader (I2C)"
DEFAULT_TITLE: Final = "NFC Reader (I2C)"
MANUFACTURER: Final = "NXP"
MODEL: Final = "PN532"

CONF_BUS: Final = "bus"
CONF_ADDRESS: Final = "address"
CONF_CONNECTION: Final = "connection"
CONF_BRIDGE_URL: Final = "bridge_url"
CONF_DEBUG: Final = "debug"
CONF_READ_NDEF: Final = "read_ndef"
CONF_DEBOUNCE: Final = "debounce_seconds"
CONF_FEEDBACK_ENABLED: Final = "feedback_enabled"
CONF_FEEDBACK_CONTROLLER: Final = "feedback_controller"
CONF_PI_GPIOCHIP: Final = "pi_gpiochip"
CONF_BUZZER_PIN: Final = "buzzer_pin"
CONF_LED_PIN: Final = "led_pin"
CONF_LED2_PIN: Final = "led2_pin"
CONF_LED2_ROLE: Final = "led2_role"
CONF_LED3_PIN: Final = "led3_pin"
CONF_LED3_ROLE: Final = "led3_role"
CONF_ACTIVE_LOW: Final = "active_low"
CONF_SUCCESS_BEEPS: Final = "success_beeps"
CONF_UNKNOWN_BEEPS: Final = "unknown_beeps"
CONF_ERROR_BEEPS: Final = "error_beeps"
CONF_BEEP_DURATION: Final = "beep_duration"
CONF_BEEP_PAUSE: Final = "beep_pause"
CONF_FEEDBACK_TYPE: Final = "feedback_type"
CONF_FEEDBACK_SCRIPT_SUCCESS: Final = "feedback_script_success"
CONF_FEEDBACK_SCRIPT_UNKNOWN: Final = "feedback_script_unknown"
CONF_FEEDBACK_SCRIPT_ERROR: Final = "feedback_script_error"

CONF_TAG_ID: Final = "tag_id"
CONF_ACTIONS: Final = "actions"
CONF_NDEF_FILTER: Final = "ndef_filter"
CONF_ENABLED: Final = "enabled"

SUBTYPE_MAPPING: Final = "mapping"

DEFAULT_BUS: Final = 1
DEFAULT_ADDRESS: Final = 0x24
DEFAULT_DEBOUNCE: Final = 2.0
DEFAULT_BRIDGE_PORT: Final = 8765
DEFAULT_BRIDGE_TIMEOUT: Final = 2.0

CONNECTION_DIRECT: Final = "direct"
CONNECTION_BRIDGE: Final = "bridge"
CONNECTION_OPTIONS: Final = (CONNECTION_DIRECT, CONNECTION_BRIDGE)
DEFAULT_BEEP_DURATION: Final = 80
DEFAULT_BEEP_PAUSE: Final = 80

FEEDBACK_TYPE_BUZZER: Final = "buzzer"
FEEDBACK_TYPE_LED: Final = "led"
FEEDBACK_TYPE_SCRIPT: Final = "script"
FEEDBACK_TYPE_OPTIONS: Final = (
    FEEDBACK_TYPE_BUZZER,
    FEEDBACK_TYPE_LED,
    FEEDBACK_TYPE_SCRIPT,
)
DEFAULT_FEEDBACK_TYPE: Final = FEEDBACK_TYPE_BUZZER

PIN_NONE: Final = "none"
PIN_P32: Final = "P32"
PIN_P34: Final = "P34"

CONTROLLER_PN532: Final = "pn532"
CONTROLLER_RASPBERRY_PI: Final = "raspberry_pi"
CONTROLLER_OPTIONS: Final = (CONTROLLER_PN532, CONTROLLER_RASPBERRY_PI)
DEFAULT_FEEDBACK_CONTROLLER: Final = CONTROLLER_PN532
DEFAULT_PI_GPIOCHIP: Final = 0

# Raspberry Pi BCM outputs that are exposed on the 40-pin header and are not
# reserved for I2C (2/3) or the UART (14/15).
PI_PIN_NUMBERS: Final[dict[str, int]] = {
    f"GPIO{pin}": pin
    for pin in (
        4, 5, 6, 7, 8, 9, 10, 11, 12, 13,
        16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27,
    )
}
PI_PIN_OPTIONS: Final = tuple(PI_PIN_NUMBERS)
PIN_OPTIONS: Final = (PIN_NONE, PIN_P32, PIN_P34, *PI_PIN_OPTIONS)

PATTERN_SUCCESS: Final = "success"
PATTERN_UNKNOWN: Final = "unknown"
PATTERN_ERROR: Final = "error"
PATTERN_OPTIONS: Final = (PATTERN_SUCCESS, PATTERN_UNKNOWN, PATTERN_ERROR)

# Extra LED meanings. The first three reuse the feedback patterns, so the
# configured pulse counts also apply to an LED assigned to that event.
ROLE_NONE: Final = "none"
ROLE_FAULT: Final = "fault"
LED_ROLE_OPTIONS: Final = (
    ROLE_NONE,
    PATTERN_SUCCESS,
    PATTERN_UNKNOWN,
    PATTERN_ERROR,
    ROLE_FAULT,
)

SERVICE_BEEP: Final = "beep"
ATTR_PATTERN: Final = "pattern"

EVENT_TAG_SCANNED: Final = f"{DOMAIN}_tag_scanned"
EVENT_UNKNOWN_TAG: Final = f"{DOMAIN}_unknown_tag"

# Polling and protocol limits.
SCAN_INTERVAL: Final = 0.05
SCAN_TIMEOUT: Final = 1.0
NDEF_READ_TIMEOUT: Final = 2.0
MAX_NDEF_BYTES: Final = 1008
ACK_TIMEOUT: Final = 0.6

# GPIO bit masks on the PN532 P3 port.
PIN_BITS: Final[dict[str, int]] = {PIN_P32: 0x04, PIN_P34: 0x10}


@dataclass(frozen=True, slots=True)
class ReaderOptions:
    """Runtime options, independent of Home Assistant."""

    debug: bool = False
    read_ndef: bool = True
    debounce_seconds: float = DEFAULT_DEBOUNCE
    feedback_enabled: bool = False
    feedback_controller: str = DEFAULT_FEEDBACK_CONTROLLER
    feedback_type: str = DEFAULT_FEEDBACK_TYPE
    pi_gpiochip: int = DEFAULT_PI_GPIOCHIP
    buzzer_pin: str = PIN_NONE
    led_pin: str = PIN_NONE
    led2_pin: str = PIN_NONE
    led2_role: str = ROLE_NONE
    led3_pin: str = PIN_NONE
    led3_role: str = ROLE_NONE
    active_low: bool = False
    success_beeps: int = 1
    unknown_beeps: int = 2
    error_beeps: int = 3
    beep_duration: int = DEFAULT_BEEP_DURATION
    beep_pause: int = DEFAULT_BEEP_PAUSE
    feedback_script_success: str = ""
    feedback_script_unknown: str = ""
    feedback_script_error: str = ""

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any] | None) -> "ReaderOptions":
        """Build options from a config entry options mapping."""

        values = data or {}

        def _bool(key: str, default: bool) -> bool:
            value = values.get(key, default)
            if isinstance(value, str):
                return value.strip().lower() in {"1", "true", "yes", "on"}
            return bool(value)

        def _float(key: str, default: float, low: float, high: float) -> float:
            try:
                value = float(values.get(key, default))
            except (TypeError, ValueError):
                return default
            return max(low, min(high, value))

        def _int(key: str, default: int, low: int, high: int) -> int:
            try:
                value = int(values.get(key, default))
            except (TypeError, ValueError):
                return default
            return max(low, min(high, value))

        def _str(key: str, default: str = "") -> str:
            value = values.get(key, default)
            if value is None:
                return ""
            if isinstance(value, str):
                return value.strip()
            return str(value)

        def _pin(key: str) -> str:
            value = str(values.get(key, PIN_NONE))
            return value if value in PIN_OPTIONS else PIN_NONE

        def _role(key: str) -> str:
            value = str(values.get(key, ROLE_NONE))
            return value if value in LED_ROLE_OPTIONS else ROLE_NONE

        def _controller(key: str, default: str) -> str:
            value = str(values.get(key, default))
            return value if value in CONTROLLER_OPTIONS else default

        def _feedback_type(key: str, default: str) -> str:
            value = str(values.get(key, default))
            return value if value in FEEDBACK_TYPE_OPTIONS else default

        return cls(
            debug=_bool(CONF_DEBUG, False),
            read_ndef=_bool(CONF_READ_NDEF, True),
            debounce_seconds=_float(CONF_DEBOUNCE, DEFAULT_DEBOUNCE, 0.0, 30.0),
            feedback_enabled=_bool(CONF_FEEDBACK_ENABLED, False),
            feedback_controller=_controller(
                CONF_FEEDBACK_CONTROLLER, DEFAULT_FEEDBACK_CONTROLLER
            ),
            feedback_type=_feedback_type(CONF_FEEDBACK_TYPE, DEFAULT_FEEDBACK_TYPE),
            pi_gpiochip=_int(CONF_PI_GPIOCHIP, DEFAULT_PI_GPIOCHIP, 0, 7),
            buzzer_pin=_pin(CONF_BUZZER_PIN),
            led_pin=_pin(CONF_LED_PIN),
            led2_pin=_pin(CONF_LED2_PIN),
            led2_role=_role(CONF_LED2_ROLE),
            led3_pin=_pin(CONF_LED3_PIN),
            led3_role=_role(CONF_LED3_ROLE),
            active_low=_bool(CONF_ACTIVE_LOW, False),
            success_beeps=_int(CONF_SUCCESS_BEEPS, 1, 0, 5),
            unknown_beeps=_int(CONF_UNKNOWN_BEEPS, 2, 0, 5),
            error_beeps=_int(CONF_ERROR_BEEPS, 3, 0, 5),
            beep_duration=_int(CONF_BEEP_DURATION, DEFAULT_BEEP_DURATION, 20, 1000),
            beep_pause=_int(CONF_BEEP_PAUSE, DEFAULT_BEEP_PAUSE, 20, 1000),
            feedback_script_success=_str(CONF_FEEDBACK_SCRIPT_SUCCESS),
            feedback_script_unknown=_str(CONF_FEEDBACK_SCRIPT_UNKNOWN),
            feedback_script_error=_str(CONF_FEEDBACK_SCRIPT_ERROR),
        )

    def as_mapping(self) -> dict[str, Any]:
        """Return a mapping suitable for an options form."""

        return {
            CONF_DEBUG: self.debug,
            CONF_READ_NDEF: self.read_ndef,
            CONF_DEBOUNCE: self.debounce_seconds,
            CONF_FEEDBACK_ENABLED: self.feedback_enabled,
            CONF_FEEDBACK_CONTROLLER: self.feedback_controller,
            CONF_PI_GPIOCHIP: self.pi_gpiochip,
            CONF_BUZZER_PIN: self.buzzer_pin,
            CONF_LED_PIN: self.led_pin,
            CONF_LED2_PIN: self.led2_pin,
            CONF_LED2_ROLE: self.led2_role,
            CONF_LED3_PIN: self.led3_pin,
            CONF_LED3_ROLE: self.led3_role,
            CONF_ACTIVE_LOW: self.active_low,
            CONF_SUCCESS_BEEPS: self.success_beeps,
            CONF_UNKNOWN_BEEPS: self.unknown_beeps,
            CONF_ERROR_BEEPS: self.error_beeps,
            CONF_BEEP_DURATION: self.beep_duration,
            CONF_BEEP_PAUSE: self.beep_pause,
            CONF_FEEDBACK_TYPE: self.feedback_type,
            CONF_FEEDBACK_SCRIPT_SUCCESS: self.feedback_script_success,
            CONF_FEEDBACK_SCRIPT_UNKNOWN: self.feedback_script_unknown,
            CONF_FEEDBACK_SCRIPT_ERROR: self.feedback_script_error,
        }
