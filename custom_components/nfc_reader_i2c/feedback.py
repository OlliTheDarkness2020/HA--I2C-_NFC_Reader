"""Buzzer and LED feedback patterns for PN532 and Raspberry Pi GPIO."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from .const import (
    CONF_BUZZER_PIN,
    CONF_FEEDBACK_CONTROLLER,
    CONF_LED_PIN,
    CONF_LED2_PIN,
    CONF_LED2_ROLE,
    CONF_LED3_PIN,
    CONF_LED3_ROLE,
    CONTROLLER_PN532,
    CONTROLLER_RASPBERRY_PI,
    DEFAULT_FEEDBACK_CONTROLLER,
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


def pi_feedback_pins(options: ReaderOptions) -> tuple[int, ...]:
    """Return the BCM output pins driven through Raspberry Pi GPIO.

    The extra LEDs are always driven through the Raspberry Pi, also when the
    buzzer and the first LED use the PN532 P32/P34 pins. That keeps the fault
    LED working even if the PN532 itself is unreachable.
    """

    pins: list[int] = []
    for pin in (
        options.buzzer_pin,
        options.led_pin,
        options.led2_pin,
        options.led3_pin,
    ):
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
    if options.feedback_controller == CONTROLLER_RASPBERRY_PI:
        for pin in (options.buzzer_pin, options.led_pin):
            number = pi_pin_number(pin)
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
            values[number] = active and role == pattern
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

    if options.feedback_controller != CONTROLLER_PN532:
        return 0
    return pin_mask(options.buzzer_pin) | pin_mask(options.led_pin)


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


def pattern_keys() -> tuple[str, ...]:
    """Return the supported pattern names."""

    return (PATTERN_SUCCESS, PATTERN_UNKNOWN, PATTERN_ERROR)
