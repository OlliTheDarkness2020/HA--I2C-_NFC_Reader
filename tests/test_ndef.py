"""Tests for Type 2 NDEF parsing."""

from __future__ import annotations

import pytest

from custom_components.nfc_reader_i2c.ndef import (
    NdefError,
    decode_message,
    find_ndef_message,
    ndef_from_memory,
    parse_type2_memory,
)


def encode_record(
    type_name: bytes,
    payload: bytes,
    *,
    tnf: int = 1,
    mb: bool = False,
    me: bool = False,
    short: bool = True,
    chunked: bool = False,
) -> bytes:
    header = tnf
    if mb:
        header |= 0x80
    if me:
        header |= 0x40
    if chunked:
        header |= 0x20
    if short:
        header |= 0x10

    result = bytes([header, len(type_name)])
    if short:
        result += bytes([len(payload)])
    else:
        result += len(payload).to_bytes(4, "big")
    return result + type_name + payload


def text_payload(text: str, language: str = "de") -> bytes:
    encoded = text.encode("utf-8")
    return bytes([len(language)]) + language.encode("ascii") + encoded


def uri_payload(prefix: int, rest: str) -> bytes:
    return bytes([prefix]) + rest.encode("utf-8")


def tlv(message: bytes) -> bytes:
    if len(message) < 0xFF:
        return b"\x03" + bytes([len(message)]) + message + b"\xFE"
    return b"\x03\xFF" + len(message).to_bytes(2, "big") + message + b"\xFE"


def type2_memory(area: bytes, *, access: int = 0x00) -> bytes:
    capacity = max(32, ((len(area) + 7) // 8) * 8)
    assert capacity <= 255 * 8
    return bytes([0xE1, 0x10, capacity // 8, access]) + area.ljust(capacity, b"\x00")


def test_parse_text_record() -> None:
    message = encode_record(b"T", text_payload("Hallo"), mb=True, me=True)
    data = parse_type2_memory(type2_memory(tlv(message)))

    assert data.error is None
    assert data.text == "Hallo"
    assert data.uri is None
    assert data.raw == message
    assert len(data.records) == 1
    assert data.records[0].language == "de"
    assert data.records[0].payload == text_payload("Hallo")


def test_parse_uri_record() -> None:
    message = encode_record(
        b"U",
        uri_payload(0x04, "example.com/path"),
        mb=True,
        me=True,
    )
    data = parse_type2_memory(type2_memory(tlv(message)))

    assert data.uri == "https://example.com/path"
    assert data.text is None
    assert data.records[0].uri == "https://example.com/path"


def test_parse_text_mime_record() -> None:
    message = encode_record(
        b"text/plain",
        b"hello mime",
        tnf=0x02,
        mb=True,
        me=True,
    )
    data = parse_type2_memory(type2_memory(tlv(message)))

    assert data.text == "hello mime"
    assert data.records[0].mime == "text/plain"


def test_parse_multiple_records() -> None:
    first = encode_record(b"T", text_payload("Hallo"), mb=True, me=False)
    second = encode_record(
        b"U",
        uri_payload(0x00, "https://example.org"),
        mb=False,
        me=True,
    )
    message = first + second
    data = parse_type2_memory(type2_memory(tlv(message)))

    assert len(data.records) == 2
    assert data.text == "Hallo"
    assert data.uri == "https://example.org"


def test_parse_long_record() -> None:
    payload = b"x" * 300
    message = encode_record(b"T", payload, mb=True, me=True, short=False)
    data = parse_type2_memory(type2_memory(tlv(message), access=0x00))

    assert data.records[0].payload == payload


def test_parse_long_tlv_length() -> None:
    payload = text_payload("y" * 300)
    message = encode_record(b"T", payload, mb=True, me=True, short=False)
    encoded = tlv(message)
    assert encoded[1] == 0xFF
    data = parse_type2_memory(type2_memory(encoded))

    assert data.text == "y" * 300
    assert data.raw == message


def test_capacity_larger_than_read_limit_is_capped() -> None:
    message = encode_record(b"T", text_payload("Hallo"), mb=True, me=True)
    # The capability container advertises 2040 bytes, but the integration
    # deliberately reads at most 1008 bytes. The TLV itself is small.
    memory = bytes([0xE1, 0x10, 0xFF, 0x00]) + tlv(message).ljust(
        1008, b"\x00"
    )

    data = parse_type2_memory(memory)

    assert data.text == "Hallo"
    assert data.raw == message


def test_empty_ndef_message() -> None:
    data = parse_type2_memory(type2_memory(b"\x03\x00\xFE"))

    assert data.error is None
    assert data.records == ()
    assert data.raw == b""
    assert data.text is None


def test_missing_ndef_tlv() -> None:
    with pytest.raises(NdefError, match="no_ndef"):
        parse_type2_memory(type2_memory(b"\xFE"))


def test_invalid_capability_container() -> None:
    with pytest.raises(NdefError, match="invalid_cc"):
        parse_type2_memory(b"\x00\x10\x04\x00" + b"\x00" * 32)

    with pytest.raises(NdefError, match="unsupported_cc_version"):
        parse_type2_memory(b"\xE1\x20\x04\x00" + b"\x00" * 32)

    with pytest.raises(NdefError, match="read_protected"):
        parse_type2_memory(type2_memory(b"\xFE", access=0x10))


def test_truncated_capability_container() -> None:
    with pytest.raises(NdefError, match="cc_truncated"):
        parse_type2_memory(b"\xE1\x10")


def test_truncated_tlv() -> None:
    with pytest.raises(NdefError, match="tlv_truncated"):
        find_ndef_message(b"\x03\x05abc")


def test_truncated_record() -> None:
    with pytest.raises(NdefError, match="record_truncated"):
        decode_message(b"\xD1\x01\x05T")


def test_chunked_record_is_rejected() -> None:
    message = encode_record(b"T", text_payload("x"), mb=True, chunked=True)
    with pytest.raises(NdefError, match="chunked_not_supported"):
        decode_message(message)


def test_invalid_uri_prefix() -> None:
    message = encode_record(
        b"U",
        bytes([0x24]) + b"https://example.com",
        mb=True,
        me=True,
    )
    with pytest.raises(NdefError, match="uri_prefix_invalid"):
        decode_message(message)


def test_ndef_from_memory_returns_error() -> None:
    data = ndef_from_memory(b"\xE1\x10\x01\x00" + b"\x00" * 8)

    assert data.error == "no_ndef"
    assert data.raw == b""


def test_text_utf16() -> None:
    language = b"en"
    encoded = "Hallo".encode("utf-16")
    payload = bytes([0x80 | len(language)]) + language + encoded
    message = encode_record(b"T", payload, mb=True, me=True)
    data = parse_type2_memory(type2_memory(tlv(message)))

    assert data.text == "Hallo"


def test_text_utf16_without_bom() -> None:
    language = b"en"
    encoded = "Hallo".encode("utf-16-le")
    payload = bytes([0x80 | len(language)]) + language + encoded
    message = encode_record(b"T", payload, mb=True, me=True)
    data = parse_type2_memory(type2_memory(tlv(message)))

    assert data.text == "Hallo"
