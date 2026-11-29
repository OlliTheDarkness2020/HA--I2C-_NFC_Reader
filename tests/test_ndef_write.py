"""Tests for NDEF encoding and Type 2 write planning."""

from __future__ import annotations

import pytest

from custom_components.nfc_reader_i2c.ndef import parse_type2_memory
from custom_components.nfc_reader_i2c.ndef_write import (
    NdefWriteError,
    build_tlv,
    encode_message,
    plan_write,
)

TAG_ID = "04A1B2C3"


def type2_memory(area: bytes, *, access: int = 0x00, capacity: int | None = None) -> bytes:
    """Build a Type 2 memory image with a capability container."""

    if capacity is None:
        capacity = max(32, ((len(area) + 7) // 8) * 8)
    return bytes([0xE1, 0x10, capacity // 8, access]) + area.ljust(capacity, b"\x00")


def apply_plan(memory: bytes, plan) -> bytes:
    """Apply a write plan to a CC + data-area memory image."""

    result = bytearray(memory)
    for page, data in plan.pages:
        start = 4 + (page - 4) * 4
        result[start : start + 4] = data
    return bytes(result)


def test_encode_text_message() -> None:
    message = encode_message(text="Hallo", language="de")
    assert message == bytes.fromhex("D1010854026465 48616C6C6F".replace(" ", ""))
    assert build_tlv(message) == b"\x03\x0c" + message + b"\xfe"


def test_encode_uri_uses_longest_prefix() -> None:
    message = encode_message(uri="https://www.example.com/x")
    assert message[3] == 0x55
    assert message[4] == 0x02
    assert message[5:] == b"example.com/x"


def test_encode_uri_without_known_prefix() -> None:
    message = encode_message(uri="urn:example:thing")
    assert message[4] == 0x13
    assert message[5:] == b"example:thing"


def test_encode_rejects_ambiguous_payload() -> None:
    with pytest.raises(NdefWriteError, match="payload_ambiguous"):
        encode_message()
    with pytest.raises(NdefWriteError, match="payload_ambiguous"):
        encode_message(text="a", uri="https://example.com")


def test_encode_rejects_invalid_text_and_language() -> None:
    with pytest.raises(NdefWriteError, match="text_empty"):
        encode_message(text="")
    with pytest.raises(NdefWriteError, match="language_invalid"):
        encode_message(text="Hallo", language="de_DE")
    with pytest.raises(NdefWriteError, match="language_invalid"):
        encode_message(text="Hallo", language="d" * 64)


def test_encode_rejects_invalid_uri() -> None:
    with pytest.raises(NdefWriteError, match="uri_empty"):
        encode_message(uri="")
    with pytest.raises(NdefWriteError, match="uri_invalid"):
        encode_message(uri="example.com")
    with pytest.raises(NdefWriteError, match="uri_invalid"):
        encode_message(uri="https://example.com/a b")


def test_long_message_uses_long_record_and_tlv() -> None:
    message = encode_message(text="x" * 300)
    assert message[0] == 0xC1
    assert int.from_bytes(message[2:6], "big") == 303
    tlv = build_tlv(message)
    assert tlv[:3] == b"\x03\xff\x01"
    assert tlv[-1] == 0xFE


def test_plan_write_text_round_trip() -> None:
    memory = type2_memory(b"\x00" * 128)
    plan = plan_write(memory, tag_id=TAG_ID, text="Hallo", language="de")

    assert plan.tag_id == TAG_ID
    assert plan.pages[0][0] == 4
    assert all(len(data) == 4 for _, data in plan.pages)
    assert plan.padded_size == (len(plan.tlv) + 3) & ~3

    written = parse_type2_memory(apply_plan(memory, plan))
    assert written.error is None
    assert written.text == "Hallo"
    assert written.records[0].language == "de"


def test_plan_write_rejects_capacity() -> None:
    memory = type2_memory(b"\x00" * 24, capacity=24)
    with pytest.raises(NdefWriteError, match="capacity_exceeded"):
        plan_write(memory, tag_id=TAG_ID, text="x" * 50)


def test_plan_write_rejects_protected_tags() -> None:
    read_only = type2_memory(b"\x00" * 64, access=0x10)
    with pytest.raises(NdefWriteError, match="read_protected"):
        plan_write(read_only, tag_id=TAG_ID, text="Hallo")

    write_only = type2_memory(b"\x00" * 64, access=0x0F)
    with pytest.raises(NdefWriteError, match="write_protected"):
        plan_write(write_only, tag_id=TAG_ID, text="Hallo")


def test_plan_write_rejects_unformatted_data_without_force() -> None:
    memory = type2_memory(b"\xaa" * 64)
    with pytest.raises(NdefWriteError, match="unformatted_tag"):
        plan_write(memory, tag_id=TAG_ID, text="Hallo")

    plan = plan_write(memory, tag_id=TAG_ID, text="Hallo", force=True)
    assert plan.pages[0] == (4, b"\x03\x0c\xd1\x01")


def test_plan_write_allows_blank_and_existing_ndef() -> None:
    blank = type2_memory(b"\x00" * 64)
    plan = plan_write(blank, tag_id=TAG_ID, text="Hallo")
    assert plan.pages

    first = plan_write(blank, tag_id=TAG_ID, text="Hallo")
    memory = apply_plan(blank, first)
    second = plan_write(memory, tag_id=TAG_ID, uri="https://example.com")
    assert second.pages


def test_plan_write_protects_tlvs_before_ndef() -> None:
    message = encode_message(text="Hallo")
    lock_tlv = b"\x01\x03\x00\x00\x00"
    memory = type2_memory(lock_tlv + build_tlv(message) + b"\x00" * 32)

    with pytest.raises(NdefWriteError, match="prefix_tlv_present"):
        plan_write(memory, tag_id=TAG_ID, text="Hallo")

    plan = plan_write(memory, tag_id=TAG_ID, text="Hallo", force=True)
    assert plan.pages[0] == (4, b"\x03\x0c\xd1\x01")


def test_plan_write_rejects_invalid_uid_and_cc() -> None:
    with pytest.raises(ValueError, match="uid_invalid_length"):
        plan_write(type2_memory(b"\x00" * 64), tag_id="1234", text="Hallo")

    with pytest.raises(NdefWriteError, match="invalid_cc"):
        plan_write(b"\x00" * 68, tag_id=TAG_ID, text="Hallo")