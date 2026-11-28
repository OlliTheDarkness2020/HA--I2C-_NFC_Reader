"""Tests for feedback pattern generation."""

from __future__ import annotations

from custom_components.nfc_reader_i2c.const import (
    CONF_BUZZER_PIN,
    CONF_FEEDBACK_CONTROLLER,
    CONF_LED2_PIN,
    CONF_LED2_ROLE,
    CONF_LED3_PIN,
    CONF_LED3_ROLE,
    CONTROLLER_PN532,
    CONTROLLER_RASPBERRY_PI,
    PATTERN_ERROR,
    PATTERN_SUCCESS,
    PIN_NONE,
    PIN_P32,
    PIN_P34,
    ROLE_FAULT,
    ROLE_NONE,
    ReaderOptions,
)
from custom_components.nfc_reader_i2c.feedback import (
    FeedbackStep,
    build_feedback_sequence,
    fault_pins,
    pattern_count,
    pi_feedback_pins,
    pi_output_values,
    pi_pin_number,
    pin_mask,
    pn532_output_value,
    validate_feedback_config,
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


def test_extra_leds_work_with_pn532_controller() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        feedback_controller=CONTROLLER_PN532,
        led2_pin="GPIO17",
        led2_role=PATTERN_SUCCESS,
        led3_pin="GPIO27",
        led3_role=ROLE_FAULT,
        success_beeps=1,
        beep_duration=100,
    )

    assert pi_feedback_pins(options) == (17, 27)
    assert build_feedback_sequence("success", options) == [
        FeedbackStep(True, 0.1),
        FeedbackStep(False, 0.0),
    ]


def test_extra_leds_pulse_only_for_their_pattern() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        feedback_controller=CONTROLLER_RASPBERRY_PI,
        buzzer_pin="GPIO18",
        led_pin="GPIO23",
        led2_pin="GPIO17",
        led2_role=PATTERN_SUCCESS,
        led3_pin="GPIO27",
        led3_role=ROLE_FAULT,
    )

    assert pi_feedback_pins(options) == (17, 18, 23, 27)
    assert fault_pins(options) == (27,)

    success = pi_output_values(True, PATTERN_SUCCESS, options)
    assert success == {18: True, 23: True, 17: True, 27: False}

    error = pi_output_values(True, PATTERN_ERROR, options)
    assert error[17] is False
    assert error[18] is True

    fault = pi_output_values(False, "", options, fault_active=True)
    assert fault == {18: False, 23: False, 17: False, 27: True}


def test_fault_pins_empty_without_fault_role() -> None:
    options = ReaderOptions(led2_pin="GPIO17", led2_role=PATTERN_ERROR)
    assert fault_pins(options) == ()


def test_validate_feedback_config() -> None:
    valid = {
        CONF_FEEDBACK_CONTROLLER: CONTROLLER_PN532,
        CONF_BUZZER_PIN: PIN_P32,
        CONF_LED2_PIN: "GPIO17",
        CONF_LED2_ROLE: PATTERN_SUCCESS,
        CONF_LED3_PIN: "GPIO27",
        CONF_LED3_ROLE: ROLE_FAULT,
    }
    assert validate_feedback_config(valid) is None

    duplicate = {
        CONF_FEEDBACK_CONTROLLER: CONTROLLER_RASPBERRY_PI,
        CONF_BUZZER_PIN: "GPIO17",
        CONF_LED2_PIN: "GPIO17",
        CONF_LED2_ROLE: PATTERN_SUCCESS,
    }
    assert validate_feedback_config(duplicate) == "duplicate_feedback_pin"

    pn532_extra = {
        CONF_FEEDBACK_CONTROLLER: CONTROLLER_PN532,
        CONF_BUZZER_PIN: PIN_P32,
        CONF_LED2_PIN: PIN_P32,
        CONF_LED2_ROLE: PATTERN_SUCCESS,
    }
    assert validate_feedback_config(pn532_extra) == "led_requires_gpio"

    role_without_pin = {
        CONF_LED2_PIN: PIN_NONE,
        CONF_LED2_ROLE: PATTERN_SUCCESS,
    }
    assert validate_feedback_config(role_without_pin) == "led_role_required"

    pin_without_role = {
        CONF_LED2_PIN: "GPIO17",
        CONF_LED2_ROLE: ROLE_NONE,
    }
    assert validate_feedback_config(pin_without_role) == "led_role_required"
    assert validate_feedback_config(pin_without_role, require_roles=False) is None
    assert validate_feedback_config(valid, require_roles=False) is None

    wrong_controller = {
        CONF_FEEDBACK_CONTROLLER: CONTROLLER_RASPBERRY_PI,
        CONF_BUZZER_PIN: PIN_P32,
    }
    assert validate_feedback_config(wrong_controller) == "wrong_controller_pin"
