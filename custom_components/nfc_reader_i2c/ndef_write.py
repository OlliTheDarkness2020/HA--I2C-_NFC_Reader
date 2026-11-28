"""NDEF encoding and Type 2 write planning."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from .const import MAX_NDEF_BYTES
from .ndef import URI_PREFIXES

TNF_WELL_KNOWN: Final = 0x01

TLV_NDEF: Final = 0x03
TLV_TERMINATOR: Final = 0xFE

# A Type 2 tag stores four bytes per page and its data area starts after the
# capability container, which occupies page 3.
PAGE_SIZE: Final = 4
FIRST_DATA_PAGE: Final = 4

LANGUAGE_MAX_LENGTH: Final = 63
DEFAULT_LANGUAGE: Final = "de"


class NdefWriteError(ValueError):
    """Raised when NDEF data cannot be encoded or does not fit the tag."""

    def __init__(self, code: str) -> None:
        """Store the machine-readable error code."""

        self.code = code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class Record:
    """One NDEF record ready to be encoded."""

    tnf: int
    type: bytes
    payload: bytes


def text_record(text: str, language: str = DEFAULT_LANGUAGE) -> Record:
    """Build an NFC Forum Text record."""

    if not text:
        raise NdefWriteError("text_empty")
    try:
        language_bytes = language.encode("ascii")
    except UnicodeError as err:
        raise NdefWriteError("language_invalid") from err
    if not 0 < len(language_bytes) <= LANGUAGE_MAX_LENGTH:
        raise NdefWriteError("language_invalid")
    try:
        encoded = text.encode("utf-8")
    except UnicodeError as err:
        raise NdefWriteError("text_invalid") from err
    payload = bytes([len(language_bytes)]) + language_bytes + encoded
    return Record(tnf=TNF_WELL_KNOWN, type=b"T", payload=payload)


def uri_record(uri: str) -> Record:
    """Build an NFC Forum URI record using the longest matching prefix."""

    value = uri.strip()
    if not value:
        raise NdefWriteError("uri_empty")

    code = 0
    for index, prefix in enumerate(URI_PREFIXES):
        if prefix and value.startswith(prefix) and len(prefix) > len(URI_PREFIXES[code]):
            code = index

    try:
        remainder = value[len(URI_PREFIXES[code]) :].encode("utf-8")
    except UnicodeError as err:
        raise NdefWriteError("uri_invalid") from err
    return Record(tnf=TNF_WELL_KNOWN, type=b"U", payload=bytes([code]) + remainder)


def encode_record(record: Record, *, first: bool, last: bool) -> bytes:
    """Encode a single record including its header byte."""

    if len(record.type) > 0xFF:
        raise NdefWriteError("record_type_too_long")

    header = record.tnf & 0x07
    if first:
        header |= 0x80
    if last:
        header |= 0x40

    payload = record.payload
    if len(payload) <= 0xFF:
        header |= 0x10
        length = bytes([len(payload)])
    else:
        length = len(payload).to_bytes(4, "big")

    return bytes([header, len(record.type)]) + length + record.type + payload


def encode_message(records: Sequence[Record]) -> bytes:
    """Encode records into one NDEF message."""

    if not records:
        raise NdefWriteError("no_records")
    last = len(records) - 1
    return b"".join(
        encode_record(record, first=index == 0, last=index == last)
        for index, record in enumerate(records)
    )


def build_message(
    *,
    text: str | None = None,
    uri: str | None = None,
    language: str = DEFAULT_LANGUAGE,
) -> bytes:
    """Build a message from the optional text and URI parts of a request."""

    records: list[Record] = []
    if text:
        records.append(text_record(text, language))
    if uri:
        records.append(uri_record(uri))
    if not records:
        raise NdefWriteError("no_content")
    return encode_message(records)


def encode_tlv(message: bytes) -> bytes:
    """Wrap an NDEF message in a TLV including the terminator."""

    length = len(message)
    if length < 0xFF:
        header = bytes([TLV_NDEF, length])
    else:
        header = bytes([TLV_NDEF, 0xFF]) + length.to_bytes(2, "big")
    return header + bytes(message) + bytes([TLV_TERMINATOR])


def capacity_from_cc(cc: bytes) -> int:
    """Return the writable data area size from a Type 2 capability container."""

    if len(cc) < 4:
        raise NdefWriteError("cc_truncated")
    if cc[0] != 0xE1:
        raise NdefWriteError("invalid_cc")
    if cc[1] != 0x10:
        raise NdefWriteError("unsupported_cc_version")
    if cc[3] & 0xF0:
        raise NdefWriteError("read_protected")
    capacity = min(cc[2] * 8, MAX_NDEF_BYTES)
    if capacity <= 0:
        raise NdefWriteError("no_ndef")
    return capacity


@dataclass(frozen=True, slots=True)
class WritePlan:
    """The pages that have to be written to store a message."""

    pages: tuple[tuple[int, bytes], ...]
    size: int
    capacity: int

    @property
    def start_page(self) -> int:
        """Return the first page of the data area."""

        return self.pages[0][0] if self.pages else FIRST_DATA_PAGE

    def as_dict(self) -> dict[str, int]:
        """Return a JSON-serializable summary."""

        return {
            "pages": len(self.pages),
            "size": self.size,
            "capacity": self.capacity,
        }


def plan_write(message: bytes, capacity: int) -> WritePlan:
    """Build the page writes for a message and verify it fits the tag."""

    if not message:
        raise NdefWriteError("no_records")
    limit = min(int(capacity), MAX_NDEF_BYTES)
    if limit <= 0:
        raise NdefWriteError("no_ndef")

    tlv = encode_tlv(message)
    if len(tlv) > limit:
        raise NdefWriteError("too_large")

    padded_size = len(tlv) + (-len(tlv) % PAGE_SIZE)
    image = tlv + bytes(padded_size - len(tlv))
    pages = tuple(
        (FIRST_DATA_PAGE + offset // PAGE_SIZE, image[offset : offset + PAGE_SIZE])
        for offset in range(0, padded_size, PAGE_SIZE)
    )
    return WritePlan(pages=pages, size=len(tlv), capacity=limit)
