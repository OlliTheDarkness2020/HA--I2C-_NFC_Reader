"""Tests for runtime option normalization."""

from __future__ import annotations

from custom_components.nfc_reader_i2c.const import (
    CONF_ACTIVE_LOW,
    CONF_BEEP_DURATION,
    CONF_BEEP_PAUSE,
    CONF_FEEDBACK_CONTROLLER,
    CONF_FEEDBACK_SCRIPT_ERROR,
    CONF_FEEDBACK_SCRIPT_SUCCESS,
    CONF_FEEDBACK_SCRIPT_UNKNOWN,
    CONF_FEEDBACK_TYPE,
    CONF_PI_GPIOCHIP,
    CONF_BUZZER_PIN,
    CONF_DEBOUNCE,
    CONF_DEBUG,
    CONF_ERROR_BEEPS,
    CONF_FEEDBACK_ENABLED,
    CONF_LED_PIN,
    CONF_LED2_PIN,
    CONF_LED2_ROLE,
    CONF_LED3_PIN,
    CONF_LED3_ROLE,
    CONF_READ_NDEF,
    CONF_SUCCESS_BEEPS,
    CONF_UNKNOWN_BEEPS,
    CONTROLLER_PN532,
    CONTROLLER_RASPBERRY_PI,
    FEEDBACK_TYPE_BUZZER,
    FEEDBACK_TYPE_LED,
    FEEDBACK_TYPE_SCRIPT,
    PATTERN_ERROR,
    PIN_NONE,
    ROLE_FAULT,
    ROLE_NONE,
    ReaderOptions,
)


def test_defaults() -> None:
    options = ReaderOptions.from_mapping({})

    assert options.debug is False
    assert options.read_ndef is True
    assert options.debounce_seconds == 2.0
    assert options.feedback_enabled is False
    assert options.feedback_controller == CONTROLLER_PN532
    assert options.feedback_type == FEEDBACK_TYPE_BUZZER
    assert options.pi_gpiochip == 0
    assert options.buzzer_pin == PIN_NONE
    assert options.led_pin == PIN_NONE
    assert options.led2_pin == PIN_NONE
    assert options.led2_role == ROLE_NONE
    assert options.led3_pin == PIN_NONE
    assert options.led3_role == ROLE_NONE
    assert options.active_low is False
    assert options.success_beeps == 1
    assert options.unknown_beeps == 2
    assert options.error_beeps == 3
    assert options.beep_duration == 80
    assert options.beep_pause == 80


def test_values_and_clamping() -> None:
    options = ReaderOptions.from_mapping(
        {
            CONF_DEBUG: True,
            CONF_READ_NDEF: False,
            CONF_DEBOUNCE: 99,
            CONF_FEEDBACK_ENABLED: True,
            CONF_FEEDBACK_CONTROLLER: CONTROLLER_RASPBERRY_PI,
            CONF_PI_GPIOCHIP: 9,
            CONF_BUZZER_PIN: "GPIO17",
            CONF_LED_PIN: "P99",
            CONF_LED2_PIN: "GPIO99",
            CONF_LED2_ROLE: "blink",
            CONF_LED3_PIN: "GPIO27",
            CONF_LED3_ROLE: PATTERN_ERROR,
            CONF_ACTIVE_LOW: True,
            CONF_SUCCESS_BEEPS: 99,
            CONF_UNKNOWN_BEEPS: -1,
            CONF_ERROR_BEEPS: 4,
            CONF_BEEP_DURATION: 1,
            CONF_BEEP_PAUSE: 9999,
        }
    )

    assert options.debug is True
    assert options.read_ndef is False
    assert options.debounce_seconds == 30.0
    assert options.feedback_enabled is True
    assert options.feedback_controller == CONTROLLER_RASPBERRY_PI
    assert options.pi_gpiochip == 7
    assert options.buzzer_pin == "GPIO17"
    assert options.led_pin == PIN_NONE
    assert options.led2_pin == PIN_NONE
    assert options.led2_role == ROLE_NONE
    assert options.led3_pin == "GPIO27"
    assert options.led3_role == PATTERN_ERROR
    assert options.active_low is True
    assert options.success_beeps == 5
    assert options.unknown_beeps == 0
    assert options.error_beeps == 4
    assert options.beep_duration == 20
    assert options.beep_pause == 1000


def test_string_booleans() -> None:
    options = ReaderOptions.from_mapping(
        {
            CONF_DEBUG: "yes",
            CONF_READ_NDEF: "false",
            CONF_FEEDBACK_ENABLED: "on",
            CONF_ACTIVE_LOW: "0",
        }
    )

    assert options.debug is True
    assert options.read_ndef is False
    assert options.feedback_enabled is True
    assert options.active_low is False


def test_invalid_controller_falls_back_to_pn532() -> None:
    options = ReaderOptions.from_mapping(
        {CONF_FEEDBACK_CONTROLLER: "mcp23017", CONF_PI_GPIOCHIP: None}
    )

    assert options.feedback_controller == CONTROLLER_PN532
    assert options.pi_gpiochip == 0


def test_invalid_numbers_use_defaults() -> None:
    options = ReaderOptions.from_mapping(
        {
            CONF_DEBOUNCE: "not-a-number",
            CONF_SUCCESS_BEEPS: "not-a-number",
            CONF_BEEP_DURATION: None,
        }
    )

    assert options.debounce_seconds == 2.0
    assert options.success_beeps == 1
    assert options.beep_duration == 80


def test_as_mapping_round_trip() -> None:
    options = ReaderOptions(
        debug=True,
        read_ndef=False,
        debounce_seconds=1.5,
        feedback_enabled=True,
        feedback_controller=CONTROLLER_RASPBERRY_PI,
        pi_gpiochip=4,
        buzzer_pin="GPIO18",
        led_pin="GPIO23",
        led2_pin="GPIO17",
        led2_role="success",
        led3_pin="GPIO27",
        led3_role=ROLE_FAULT,
        active_low=True,
        success_beeps=2,
        unknown_beeps=3,
        error_beeps=4,
        beep_duration=120,
        beep_pause=40,
    )

    assert ReaderOptions.from_mapping(options.as_mapping()) == options

def test_feedback_type_values() -> None:
    assert (
        ReaderOptions.from_mapping({CONF_FEEDBACK_TYPE: FEEDBACK_TYPE_LED}).feedback_type
        == FEEDBACK_TYPE_LED
    )
    assert (
        ReaderOptions.from_mapping(
            {CONF_FEEDBACK_TYPE: FEEDBACK_TYPE_SCRIPT}
        ).feedback_type
        == FEEDBACK_TYPE_SCRIPT
    )


def test_invalid_feedback_type_uses_default() -> None:
    for value in ("carrier-pigeon", "", None, 42):
        options = ReaderOptions.from_mapping({CONF_FEEDBACK_TYPE: value})
        assert options.feedback_type == FEEDBACK_TYPE_BUZZER


def test_script_options_round_trip() -> None:
    options = ReaderOptions(
        feedback_enabled=True,
        feedback_type=FEEDBACK_TYPE_SCRIPT,
        feedback_script_success="script.tag_ok",
        feedback_script_unknown="script.tag_unknown",
        feedback_script_error="script.tag_error",
    )

    assert ReaderOptions.from_mapping(options.as_mapping()) == options
    assert options.as_mapping()[CONF_FEEDBACK_SCRIPT_SUCCESS] == "script.tag_ok"


def test_missing_scripts_become_empty_strings() -> None:
    options = ReaderOptions.from_mapping(
        {
            CONF_FEEDBACK_SCRIPT_SUCCESS: None,
            CONF_FEEDBACK_SCRIPT_UNKNOWN: " script.tag_unknown ",
            CONF_FEEDBACK_SCRIPT_ERROR: 123,
        }
    )

    assert options.feedback_script_success == ""
    assert options.feedback_script_unknown == "script.tag_unknown"
    assert options.feedback_script_error == "123"
