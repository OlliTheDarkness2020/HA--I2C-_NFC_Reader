"""Buzzer and LED feedback patterns for PN532 and Raspberry Pi GPIO."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from .const import (
    CONTROLLER_PN532,
    CONTROLLER_RASPBERRY_PI,
    PATTERN_ERROR,
    PATTERN_SUCCESS,
    PATTERN_UNKNOWN,
    PI_PIN_NUMBERS,
    PIN_BITS,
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
    """Return the configured Raspberry Pi BCM output pins."""

    if options.feedback_controller != CONTROLLER_RASPBERRY_PI:
        return ()
    pins: list[int] = []
    for pin in (options.buzzer_pin, options.led_pin):
        number = pi_pin_number(pin)
        if number is not None and number not in pins:
            pins.append(number)
    return tuple(sorted(pins))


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

    if options.feedback_controller == CONTROLLER_PN532:
        if not pn532_pin_bits(options):
            return []
    elif options.feedback_controller == CONTROLLER_RASPBERRY_PI:
        if not pi_feedback_pins(options):
            return []
    else:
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
