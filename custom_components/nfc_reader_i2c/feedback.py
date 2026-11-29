"""Buzzer and LED feedback patterns for PN532 and Raspberry Pi GPIO."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from .const import (
    CONF_BUZZER_PIN,
    CONF_FEEDBACK_CONTROLLER,
    CONF_FEEDBACK_ENABLED,
    CONF_FEEDBACK_SCRIPT_ERROR,
    CONF_FEEDBACK_SCRIPT_SUCCESS,
    CONF_FEEDBACK_SCRIPT_UNKNOWN,
    CONF_FEEDBACK_TYPE,
    CONF_LED_PIN,
    CONF_LED2_PIN,
    CONF_LED2_ROLE,
    CONF_LED3_PIN,
    CONF_LED3_ROLE,
    CONTROLLER_PN532,
    CONTROLLER_RASPBERRY_PI,
    DEFAULT_FEEDBACK_CONTROLLER,
    DEFAULT_FEEDBACK_TYPE,
    FEEDBACK_TYPE_BUZZER,
    FEEDBACK_TYPE_LED,
    FEEDBACK_TYPE_SCRIPT,
    PATTERN_ERROR,
    PATTERN_SUCCESS,
    PATTERN_UNKNOWN,
    PI_PIN_NUMBERS,
    PI_PIN_OPTIONS,
    PIN_BITS,
    PIN_NONE,
    PIN_P32,
    PIN_P34,
    ROLE_FAULT,
    ROLE_NONE,
    ReaderOptions,
)

PatternSequence: Final = list["FeedbackStep"]


@dataclass(frozen=True, slots=True)
class FeedbackStep:
    """One logical on/off step of a feedback pattern."""

    active: bool
    delay: float


def pattern_count(pattern: str, options: ReaderOptions) -> int:
    """Return the configured number of pulses for a pattern."""

    if pattern == PATTERN_SUCCESS:
        return options.success_beeps
    if pattern == PATTERN_UNKNOWN:
        return options.unknown_beeps
    if pattern == PATTERN_ERROR:
        return options.error_beeps
    return 0


def pin_mask(pin: str) -> int:
    """Return the PN532 P3 bit for a configured pin."""

    return PIN_BITS.get(pin, 0)


def pi_pin_number(pin: str) -> int | None:
    """Return the BCM number for a Raspberry Pi pin selection."""

    return PI_PIN_NUMBERS.get(pin)


def hardware_feedback_enabled(options: ReaderOptions) -> bool:
    """Return whether the feedback type drives GPIO outputs."""

    return options.feedback_type in (FEEDBACK_TYPE_BUZZER, FEEDBACK_TYPE_LED)


def buzzer_feedback_enabled(options: ReaderOptions) -> bool:
    """Return whether the buzzer takes part in the feedback."""

    return options.feedback_type == FEEDBACK_TYPE_BUZZER


def pi_feedback_pins(options: ReaderOptions) -> tuple[int, ...]:
    """Return the BCM output pins driven through Raspberry Pi GPIO.

    The extra LEDs are always driven through the Raspberry Pi, also when the
    buzzer and the first LED use the PN532 P32/P34 pins. That keeps the fault
    LED working even if the PN532 itself is unreachable.
    """

    if not hardware_feedback_enabled(options):
        return ()

    selected: list[str] = []
    if options.feedback_controller == CONTROLLER_RASPBERRY_PI:
        if buzzer_feedback_enabled(options):
            selected.append(options.buzzer_pin)
        selected.append(options.led_pin)
    selected.extend((options.led2_pin, options.led3_pin))

    pins: list[int] = []
    for pin in selected:
        number = pi_pin_number(pin)
        if number is not None and number not in pins:
            pins.append(number)
    return tuple(sorted(pins))


def fault_pins(options: ReaderOptions) -> tuple[int, ...]:
    """Return the BCM pins assigned to the reader fault state."""

    pins: list[int] = []
    for pin, role in (
        (options.led2_pin, options.led2_role),
        (options.led3_pin, options.led3_role),
    ):
        number = pi_pin_number(pin)
        if role == ROLE_FAULT and number is not None and number not in pins:
            pins.append(number)
    return tuple(sorted(pins))


def pi_output_values(
    active: bool,
    pattern: str,
    options: ReaderOptions,
    fault_active: bool = False,
) -> dict[int, bool]:
    """Return the logical Raspberry Pi output values for one feedback step."""

    values: dict[int, bool] = {}
    hardware = hardware_feedback_enabled(options)
    if hardware and options.feedback_controller == CONTROLLER_RASPBERRY_PI:
        if buzzer_feedback_enabled(options):
            number = pi_pin_number(options.buzzer_pin)
            if number is not None:
                values[number] = active
        number = pi_pin_number(options.led_pin)
        if number is not None:
            values[number] = active

    for pin, role in (
        (options.led2_pin, options.led2_role),
        (options.led3_pin, options.led3_role),
    ):
        number = pi_pin_number(pin)
        if number is None:
            continue
        if role == ROLE_FAULT:
            values[number] = fault_active
        else:
            values[number] = hardware and active and role == pattern
    return values


def validate_feedback_config(
    data: Mapping[str, Any],
    *,
    require_roles: bool = True,
) -> str | None:
    """Return a form error key for an inconsistent feedback configuration.

    With require_roles=False a configured extra LED may still wait for its
    meaning, which the options flow asks for on a separate step.
    """

    controller = str(
        data.get(CONF_FEEDBACK_CONTROLLER, DEFAULT_FEEDBACK_CONTROLLER)
    )
    buzzer = str(data.get(CONF_BUZZER_PIN, PIN_NONE))
    led = str(data.get(CONF_LED_PIN, PIN_NONE))

    for pin in (buzzer, led):
        if pin == PIN_NONE:
            continue
        if controller == CONTROLLER_PN532 and pin not in (PIN_P32, PIN_P34):
            return "wrong_controller_pin"
        if controller == CONTROLLER_RASPBERRY_PI and pin not in PI_PIN_OPTIONS:
            return "wrong_controller_pin"

    extra_pins: list[str] = []
    for pin_key, role_key in (
        (CONF_LED2_PIN, CONF_LED2_ROLE),
        (CONF_LED3_PIN, CONF_LED3_ROLE),
    ):
        pin = str(data.get(pin_key, PIN_NONE))
        role = str(data.get(role_key, ROLE_NONE))
        if pin == PIN_NONE:
            if role != ROLE_NONE:
                return "led_role_required"
            continue
        if pin not in PI_PIN_OPTIONS:
            return "led_requires_gpio"
        if require_roles and role == ROLE_NONE:
            return "led_role_required"
        extra_pins.append(pin)

    pins = [pin for pin in (buzzer, led, *extra_pins) if pin != PIN_NONE]
    if len(set(pins)) != len(pins):
        return "duplicate_feedback_pin"
    return None


def pn532_pin_bits(options: ReaderOptions) -> int:
    """Return the configured PN532 P3 output bits."""

    if not hardware_feedback_enabled(options):
        return 0
    if options.feedback_controller != CONTROLLER_PN532:
        return 0
    bits = pin_mask(options.led_pin)
    if buzzer_feedback_enabled(options):
        bits |= pin_mask(options.buzzer_pin)
    return bits


def pn532_output_value(active: bool, options: ReaderOptions) -> int:
    """Return the PN532 P3 value for an active or inactive feedback step."""

    bits = pn532_pin_bits(options)
    if active:
        return 0 if options.active_low else bits
    return bits if options.active_low else 0


def build_feedback_sequence(
    pattern: str,
    options: ReaderOptions,
) -> PatternSequence:
    """Build logical (active, delay) steps for a feedback pattern."""

    if not options.feedback_enabled:
        return []

    if not hardware_feedback_enabled(options):
        return []

    if not pn532_pin_bits(options) and not pi_feedback_pins(options):
        return []

    count = pattern_count(pattern, options)
    if count <= 0:
        return []

    duration = options.beep_duration / 1000
    pause = options.beep_pause / 1000

    sequence: PatternSequence = []
    for index in range(count):
        sequence.append(FeedbackStep(True, duration))
        sequence.append(FeedbackStep(False, pause if index < count - 1 else 0.0))
    return sequence


_SCRIPT_OPTION_BY_PATTERN: Final = {
    PATTERN_SUCCESS: "feedback_script_success",
    PATTERN_UNKNOWN: "feedback_script_unknown",
    PATTERN_ERROR: "feedback_script_error",
}


def feedback_script_for_pattern(pattern: str, options: ReaderOptions) -> str:
    """Return the script entity configured for a feedback pattern."""

    attribute = _SCRIPT_OPTION_BY_PATTERN.get(pattern)
    if attribute is None:
        return ""
    return str(getattr(options, attribute, "") or "").strip()


def feedback_script_data(
    pattern: str,
    options: ReaderOptions,
    variables: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Return the 'script.turn_on' payload for a pattern, if one is configured."""

    script_id = feedback_script_for_pattern(pattern, options)
    if not script_id:
        return None

    payload = dict(variables or {})
    payload["pattern"] = pattern
    return {"entity_id": script_id, "variables": payload}


def _script_values(data: Mapping[str, Any]) -> tuple[str, ...]:
    """Return the three configured script entity ids."""

    return tuple(
        str(data.get(key) or "").strip()
        for key in (
            CONF_FEEDBACK_SCRIPT_SUCCESS,
            CONF_FEEDBACK_SCRIPT_UNKNOWN,
            CONF_FEEDBACK_SCRIPT_ERROR,
        )
    )


def validate_feedback_scripts(data: Mapping[str, Any]) -> str | None:
    """Return a form error key for an inconsistent script feedback setup."""

    feedback_type = str(data.get(CONF_FEEDBACK_TYPE, DEFAULT_FEEDBACK_TYPE))
    if feedback_type != FEEDBACK_TYPE_SCRIPT:
        return None

    enabled: Any = data.get(CONF_FEEDBACK_ENABLED, False)
    if isinstance(enabled, str):
        enabled = enabled.strip().lower() in {"1", "true", "yes", "on"}
    if not enabled:
        return None

    scripts = _script_values(data)
    for script in scripts:
        if script and not script.startswith("script."):
            return "feedback_script_invalid"
    if not any(scripts):
        return "feedback_script_missing"
    return None


def pattern_keys() -> tuple[str, ...]:
    """Return the supported pattern names."""

    return (PATTERN_SUCCESS, PATTERN_UNKNOWN, PATTERN_ERROR)
