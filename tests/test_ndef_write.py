"""Tests for NDEF encoding and Type 2 write planning."""

from __future__ import annotations

import pytest

from custom_components.nfc_reader_i2c import ndef
from custom_components.nfc_reader_i2c.ndef_write import (
    NdefWriteError,
    build_message,
    capacity_from_cc,
    encode_message,
    encode_tlv,
    plan_write,
    text_record,
    uri_record,
)


def test_text_record_bytes() -> None:
    message = encode_message([text_record("Flurlicht", "de")])
    assert message == bytes.fromhex("d1010c54026465466c75726c69636874")


def test_single_record_header_flags() -> None:
    message = encode_message([text_record("a")])
    assert message[0] == 0xD1


def test_multiple_records_set_begin_and_end_flags() -> None:
    first = text_record("a")
    message = encode_message([first, uri_record("https://x.de")])
    assert message[0] == 0x91
    offset = 4 + len(first.payload)
    assert message[offset] == 0x51


def test_message_roundtrip_through_reader() -> None:
    message = build_message(
        text="Flurlicht",
        uri="https://example.com/tuer",
        language="de",
    )
    records = ndef.decode_message(message)
    assert records[0].text == "Flurlicht"
    assert records[0].language == "de"
    assert records[1].uri == "https://example.com/tuer"


def test_uri_record_uses_longest_prefix() -> None:
    assert uri_record("https://www.example.com").payload[0] == 2
    assert uri_record("https://example.com").payload[0] == 4
    assert uri_record("tel:+49123").payload[0] == 5
    assert uri_record("custom:abc").payload[0] == 0


def test_encode_tlv_short_and_long_form() -> None:
    assert encode_tlv(bytes(10)) == b"\x03\x0a" + bytes(10) + b"\xfe"
    assert encode_tlv(bytes(254))[:2] == b"\x03\xfe"
    assert encode_tlv(bytes(255))[:4] == b"\x03\xff\x00\xff"


def test_capacity_from_cc() -> None:
    assert capacity_from_cc(bytes([0xE1, 0x10, 0x12, 0x00])) == 144
    assert capacity_from_cc(bytes([0xE1, 0x10, 0x3E, 0x00])) == 496


@pytest.mark.parametrize(
    ("cc", "code"),
    [
        (bytes([0x00, 0x10, 0x12, 0x00]), "invalid_cc"),
        (bytes([0xE1, 0x20, 0x12, 0x00]), "unsupported_cc_version"),
        (bytes([0xE1, 0x10, 0x12, 0x10]), "read_protected"),
        (bytes([0xE1, 0x10, 0x00, 0x00]), "no_ndef"),
        (b"\xe1", "cc_truncated"),
    ],
)
def test_capacity_from_cc_errors(cc: bytes, code: str) -> None:
    with pytest.raises(NdefWriteError, match=code):
        capacity_from_cc(cc)


def test_plan_write_uses_page_aligned_chunks() -> None:
    plan = plan_write(build_message(text="Flurlicht"), 144)
    assert plan.pages[0][0] == 4
    assert all(len(chunk) == 4 for _, chunk in plan.pages)
    assert len(plan.pages) * 4 == plan.size + (-plan.size % 4)


def test_plan_write_roundtrip_through_reader() -> None:
    message = build_message(text="Küche", uri="https://example.com/kueche")
    plan = plan_write(message, 144)
    image = b"".join(chunk for _, chunk in plan.pages)
    assert ndef.find_ndef_message(image) == message


def test_plan_write_accepts_largest_message() -> None:
    plan = plan_write(build_message(text="x" * 134), 144)
    assert plan.size == 144


def test_plan_write_rejects_oversized_message() -> None:
    with pytest.raises(NdefWriteError, match="too_large"):
        plan_write(build_message(text="x" * 139), 144)


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"text": ""}, "no_content"),
        ({"uri": "   "}, "uri_empty"),
        ({"text": "a", "language": "x" * 64}, "language_invalid"),
    ],
)
def test_build_message_validation(kwargs: dict[str, str], code: str) -> None:
    with pytest.raises(NdefWriteError, match=code):
        build_message(**kwargs)
