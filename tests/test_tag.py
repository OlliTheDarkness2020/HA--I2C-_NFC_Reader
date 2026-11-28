"""Tests for tag helpers and the TagScan model."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from custom_components.nfc_reader_i2c.ndef import NdefData
from custom_components.nfc_reader_i2c.tag import (
    InvalidUidError,
    TagScan,
    classify_tag,
    format_uid,
    is_type2,
    normalize_uid,
    uid_from_bytes,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("04a2b3c4", "04A2B3C4"),
        ("04:A2:B3:C4", "04A2B3C4"),
        ("04-A2-B3-C4", "04A2B3C4"),
        (" 04 A2 B3 C4 ", "04A2B3C4"),
        ("04A2B3C4D5E6F7", "04A2B3C4D5E6F7"),
        ("04A2B3C4D5E6F708090A", "04A2B3C4D5E6F708090A"),
    ],
)
def test_normalize_uid(raw: str, expected: str) -> None:
    assert normalize_uid(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "04A2B3", "04A2B3C", "04A2B3C4D5", "04A2B3C4G5", "0x04A2B3C4"],
)
def test_normalize_uid_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(InvalidUidError):
        normalize_uid(raw)


def test_format_uid() -> None:
    assert format_uid("04a2b3c4") == "04:A2:B3:C4"
    assert format_uid("04A2B3C4D5E6F7") == "04:A2:B3:C4:D5:E6:F7"


def test_uid_from_bytes() -> None:
    assert uid_from_bytes(bytes.fromhex("04a2b3c4")) == "04A2B3C4"


def test_classify_tag() -> None:
    assert classify_tag(0x0044, 0x00) == "Mifare Ultralight / NTAG"
    assert classify_tag(0x0004, 0x08) == "Mifare Classic 1K"
    assert classify_tag(0x0002, 0x18) == "Mifare Classic 4K"
    assert classify_tag(0x0344, 0x20) == "ISO 14443-4 (DESFire / JavaCard)"
    assert classify_tag(0x0000, 0x20) == "ISO 14443-4 (DESFire / JavaCard)"
    assert classify_tag(0x0000, 0x28) == "SmartMX"
    assert classify_tag(0x0000, 0x60) == "ISO 14443-4"
    assert classify_tag(0x0000, 0x08) == "Mifare Classic 1K"


def test_is_type2() -> None:
    assert is_type2(0x0044, 0x00)
    assert not is_type2(0x0004, 0x08)


def test_tag_scan_as_dict() -> None:
    scan = TagScan(
        uid="04A2B3C4",
        uid_bytes=bytes.fromhex("04a2b3c4"),
        atqa=0x0044,
        sak=0x00,
        tag_type="Mifare Ultralight / NTAG",
        timestamp=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
        ndef=NdefData(text="hello", raw=b"raw"),
    )
    data = scan.as_dict(include_raw=True)
    assert data["tag_id"] == "04:A2:B3:C4"
    assert data["atqa"] == "0x0044"
    assert data["sak"] == "0x00"
    assert data["uid_bytes"] == "04A2B3C4"
    assert data["ndef"]["text"] == "hello"
    assert data["ndef"]["raw_hex"] == "726177"
    assert "uid_bytes" not in scan.as_dict()
