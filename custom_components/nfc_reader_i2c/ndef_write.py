"""NDEF encoding and Type 2 write planning.

The reader only writes the NDEF TLV starting at page 4.  UID, capability
container, lock and OTP pages are deliberately left untouched.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final
from urllib.parse import urlsplit

from .const import MAX_NDEF_BYTES
from .ndef import URI_PREFIXES, NdefError
from .tag import normalize_uid

_LANGUAGE_RE: Final = re.compile(r"^[A-Za-z]{1,8}(?:-[A-Za-z0-9]{1,8})*$")
_BLANK_BYTES: Final = (0x00, 0xFF)
_NDEF_TLV: Final = 0x03
_NDEF_TERMINATOR: Final = 0xFE


class NdefWriteError(ValueError):
    """Raised when a tag or payload cannot be written safely."""

    def __init__(
        self,
        code: str,
        *,
        tag_id: str | None = None,
        pages_written: int = 0,
    ) -> None:
        """Initialize the error with a stable machine-readable code."""

        super().__init__(code)
        self.code = code
        self.tag_id = tag_id
        self.pages_written = pages_written


@dataclass(frozen=True, slots=True)
class WritePlan:
    """A validated, page-aligned write plan for one Type 2 tag."""

    tag_id: str
    capacity: int
    tlv: bytes
    pages: tuple[tuple[int, bytes], ...]

    @property
    def padded_size(self) -> int:
        """Return the page-aligned number of bytes written."""

        return len(self.pages) * 4


def _encode_text_record(text: str, language: str) -> bytes:
    """Encode one NFC Forum Text record."""

    if not text:
        raise NdefWriteError("text_empty")
    if not language or len(language) > 63 or not _LANGUAGE_RE.fullmatch(language):
        raise NdefWriteError("language_invalid")

    language_bytes = language.encode("ascii")
    payload = bytes([len(language_bytes)]) + language_bytes + text.encode("utf-8")
    return _encode_record(0x01, b"T", payload)


def _encode_uri_record(uri: str) -> bytes:
    """Encode one NFC Forum URI record."""

    if not uri:
        raise NdefWriteError("uri_empty")
    if any(char.isspace() or ord(char) < 0x20 for char in uri):
        raise NdefWriteError("uri_invalid")
    parsed = urlsplit(uri)
    if not parsed.scheme:
        raise NdefWriteError("uri_invalid")

    best_code = 0
    best_prefix = ""
    for code, prefix in enumerate(URI_PREFIXES):
        if len(prefix) > len(best_prefix) and uri.startswith(prefix):
            best_code = code
            best_prefix = prefix

    payload = bytes([best_code]) + uri[len(best_prefix) :].encode("utf-8")
    return _encode_record(0x01, b"U", payload)


def _encode_record(tnf: int, record_type: bytes, payload: bytes) -> bytes:
    """Encode one short or normal NDEF record without an ID."""

    short_record = len(payload) < 0x100
    header = 0xC0 | tnf
    if short_record:
        header |= 0x10
        return bytes([header, len(record_type), len(payload)]) + record_type + payload
    return (
        bytes([header, len(record_type)])
        + len(payload).to_bytes(4, "big")
        + record_type
        + payload
    )


def encode_message(
    *,
    text: str | None = None,
    uri: str | None = None,
    language: str = "en",
) -> bytes:
    """Encode exactly one text or URI NDEF message."""

    if (text is None) == (uri is None):
        raise NdefWriteError("payload_ambiguous")
    if text is not None:
        return _encode_text_record(text, language)
    assert uri is not None
    return _encode_uri_record(uri)


def build_tlv(message: bytes) -> bytes:
    """Wrap an NDEF message in a Type 2 NDEF TLV with terminator."""

    length = len(message)
    if length < 0xFF:
        header = bytes([_NDEF_TLV, length])
    else:
        header = bytes([_NDEF_TLV, 0xFF]) + length.to_bytes(2, "big")
    return header + message + bytes([_NDEF_TERMINATOR])


def _is_blank(area: bytes) -> bool:
    """Return whether the data area contains no meaningful data."""

    return all(byte in _BLANK_BYTES for byte in area)


def _ndef_tlv_start(area: bytes) -> int:
    """Return the offset of the NDEF TLV, skipping TLVs before it."""

    offset = 0
    while offset < len(area):
        start = offset
        tlv_type = area[offset]
        offset += 1

        if tlv_type == 0x00:
            continue
        if tlv_type == 0xFE:
            break
        if offset >= len(area):
            raise NdefError("tlv_truncated")
        length = area[offset]
        offset += 1
        if length == 0xFF:
            if offset + 2 > len(area):
                raise NdefError("tlv_truncated")
            length = int.from_bytes(area[offset : offset + 2], "big")
            offset += 2
        if offset + length > len(area):
            raise NdefError("tlv_truncated")
        offset += length
        if tlv_type == 0x03:
            return start
    raise NdefError("no_ndef")


def _validate_memory(memory: bytes) -> tuple[int, bytes]:
    """Validate the CC and return capacity and data area."""

    if len(memory) < 4:
        raise NdefWriteError("cc_truncated")
    if memory[0] != 0xE1:
        raise NdefWriteError("invalid_cc")
    if memory[1] & 0xF0 != 0x10:
        raise NdefWriteError("unsupported_cc_version")
    if memory[3] & 0xF0:
        raise NdefWriteError("read_protected")
    if memory[3] & 0x0F:
        raise NdefWriteError("write_protected")

    capacity = min(memory[2] * 8, MAX_NDEF_BYTES)
    if capacity <= 0:
        raise NdefWriteError("no_ndef")
    area = memory[4 : 4 + capacity]
    if len(area) < capacity:
        raise NdefWriteError("cc_truncated")
    return capacity, area


def plan_write(
    memory: bytes,
    *,
    tag_id: str,
    text: str | None = None,
    uri: str | None = None,
    language: str = "en",
    force: bool = False,
) -> WritePlan:
    """Validate a tag and build a page-aligned write plan."""

    normalized_tag = normalize_uid(tag_id)
    capacity, area = _validate_memory(memory)

    if not _is_blank(area):
        try:
            ndef_start = _ndef_tlv_start(area)
        except NdefError:
            # A malformed TLV that starts with 0x03 can be repaired.  Anything
            # else may be proprietary data and must not be overwritten by
            # accident.
            if area[0] != _NDEF_TLV and not force:
                raise NdefWriteError("unformatted_tag") from None
        else:
            # Never overwrite lock control or other TLVs before the NDEF
            # message.  Leading zero padding is harmless.
            if ndef_start and not force and any(area[:ndef_start]):
                raise NdefWriteError("prefix_tlv_present")

    message = encode_message(text=text, uri=uri, language=language)
    tlv = build_tlv(message)
    padded_length = (len(tlv) + 3) & ~3
    if padded_length > capacity:
        raise NdefWriteError("capacity_exceeded")

    pages: list[tuple[int, bytes]] = []
    for offset in range(0, padded_length, 4):
        chunk = tlv[offset : offset + 4].ljust(4, b"\x00")
        page = 4 + offset // 4
        if page < 4:
            raise NdefWriteError("protected_page")
        pages.append((page, chunk))

    return WritePlan(
        tag_id=normalized_tag,
        capacity=capacity,
        tlv=tlv,
        pages=tuple(pages),
    )