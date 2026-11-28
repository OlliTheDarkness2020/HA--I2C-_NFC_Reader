"""Tests for feedback pattern generation."""

from __future__ import annotations

from custom_components.nfc_reader_i2c.const import (
    CONTROLLER_PN532,
    CONTROLLER_RASPBERRY_PI,
    PIN_NONE,
    PIN_P32,
    PIN_P34,
    ReaderOptions,
)
from custom_components.nfc_reader_i2c.feedback import (
    FeedbackStep,
    build_feedback_sequence,
    pattern_count,
    pi_feedback_pins,
    pi_pin_number,
    pin_mask,
    pn532_output_value,
)


def test_pin_mask() -> None:
    assert pin_mask(PIN_P32) == 0x04
    assert pin_mask(PIN_P34) == 0x10
    assert pin_mask(PIN_NONE) == 0
    assert pin_mask("P99") == 0


def test_pi_pin_number() -> None:
    assert pi_pin_number("GPIO17") == 17
    assert pi_pin_number(PIN_P32) is None
    assert pi_pin_number(PIN_NONE) is None


def test_default_options_have_no_sequence() -> None:
    assert build_feedback_sequence("success", ReaderOptions()) == []


def test_sequence_for_pn532_success() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        feedback_controller=CONTROLLER_PN532,
        buzzer_pin=PIN_P32,
        success_beeps=2,
        beep_duration=100,
        beep_pause=50,
    )
    assert build_feedback_sequence("success", options) == [
        FeedbackStep(True, 0.1),
        FeedbackStep(False, 0.05),
        FeedbackStep(True, 0.1),
        FeedbackStep(False, 0.0),
    ]


def test_pn532_active_low() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        led_pin=PIN_P34,
        active_low=True,
    )
    assert pn532_output_value(True, options) == 0x00
    assert pn532_output_value(False, options) == 0x10


def test_sequence_for_raspberry_pi() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        feedback_controller=CONTROLLER_RASPBERRY_PI,
        buzzer_pin="GPIO17",
        led_pin="GPIO27",
        success_beeps=1,
        beep_duration=100,
        beep_pause=50,
    )
    assert pi_feedback_pins(options) == (17, 27)
    assert build_feedback_sequence("success", options) == [
        FeedbackStep(True, 0.1),
        FeedbackStep(False, 0.0),
    ]


def test_pi_sequence_without_valid_pins() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        feedback_controller=CONTROLLER_RASPBERRY_PI,
        buzzer_pin=PIN_P32,
    )
    assert pi_feedback_pins(options) == ()
    assert build_feedback_sequence("success", options) == []


def test_no_sequence_without_pins() -> None:
    options = ReaderOptions(feedback_enabled=True, success_beeps=3)
    assert build_feedback_sequence("success", options) == []


def test_no_sequence_with_zero_pulses() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        buzzer_pin=PIN_P32,
        error_beeps=0,
    )
    assert build_feedback_sequence("error", options) == []


def test_pattern_counts() -> None:
    options = ReaderOptions(success_beeps=1, unknown_beeps=2, error_beeps=3)
    assert pattern_count("success", options) == 1
    assert pattern_count("unknown", options) == 2
    assert pattern_count("error", options) == 3
    assert pattern_count("other", options) == 0
