"""NFC Data Exchange Format (NDEF) parsing for Type 2 tags."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from .const import MAX_NDEF_BYTES

# NFC Forum URI record identifier codes (0x00 - 0x23).
URI_PREFIXES: Final = (
    "",
    "http://www.",
    "https://www.",
    "http://",
    "https://",
    "tel:",
    "mailto:",
    "ftp://anonymous:anonymous@",
    "ftp://ftp.",
    "ftps://",
    "sftp://",
    "smb://",
    "nfs://",
    "ftp://",
    "dav://",
    "news:",
    "telnet://",
    "imap:",
    "rtsp://",
    "urn:",
    "pop:",
    "sip:",
    "sips:",
    "tftp:",
    "btspp://",
    "btl2cap://",
    "btgoep://",
    "tcpobex://",
    "irdaobex://",
    "file://",
    "urn:epc:id:",
    "urn:epc:tag:",
    "urn:epc:pat:",
    "urn:epc:raw:",
    "urn:epc:",
    "urn:nfc:",
)


class NdefError(ValueError):
    """Raised when a tag does not contain valid NDEF data."""


@dataclass(frozen=True, slots=True)
class NdefRecord:
    """A decoded NDEF record."""

    tnf: int
    type: str
    payload: bytes
    text: str | None = None
    uri: str | None = None
    language: str | None = None
    mime: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation."""

        return {
            "tnf": self.tnf,
            "type": self.type,
            "text": self.text,
            "uri": self.uri,
            "language": self.language,
            "mime": self.mime,
            "payload_hex": self.payload.hex().upper(),
        }


@dataclass(frozen=True, slots=True)
class NdefData:
    """The NDEF result for one tag."""

    records: tuple[NdefRecord, ...] = ()
    text: str | None = None
    uri: str | None = None
    raw: bytes = b""
    error: str | None = None

    @property
    def size(self) -> int:
        """Return the size of the raw NDEF message."""

        return len(self.raw)

    def as_dict(self, *, include_raw: bool = True) -> dict[str, Any]:
        """Return a JSON-serializable representation."""

        result: dict[str, Any] = {
            "records": [record.as_dict() for record in self.records],
            "text": self.text,
            "uri": self.uri,
            "size": self.size,
            "error": self.error,
        }
        if include_raw:
            result["raw_hex"] = self.raw.hex().upper()
        return result


def _decode_text(payload: bytes) -> tuple[str, str]:
    """Decode an NFC Forum Text record payload."""

    if not payload:
        raise NdefError("text_truncated")
    status = payload[0]
    language_length = status & 0x3F
    if len(payload) < 1 + language_length:
        raise NdefError("text_truncated")
    language = payload[1 : 1 + language_length].decode("ascii", errors="replace")
    encoded = payload[1 + language_length :]
    encoding = "utf-16" if status & 0x80 else "utf-8"
    return text_decode(encoded, encoding), language


def text_decode(data: bytes, encoding: str) -> str:
    """Decode text, tolerating malformed UTF-16 input."""

    try:
        return data.decode(encoding)
    except UnicodeError:
        if encoding == "utf-16":
            try:
                return data.decode("utf-16-le")
            except UnicodeError:
                pass
        return data.decode(encoding, errors="replace")


def _decode_uri(payload: bytes) -> str:
    """Decode an NFC Forum URI record payload."""

    if not payload:
        raise NdefError("uri_truncated")
    code = payload[0]
    if code >= len(URI_PREFIXES):
        raise NdefError("uri_prefix_invalid")
    return URI_PREFIXES[code] + payload[1:].decode("utf-8", errors="replace")


def _decode_record(tnf: int, record_type: bytes, payload: bytes) -> NdefRecord:
    """Decode one record."""

    type_name = record_type.decode("ascii", errors="replace")

    if tnf == 0x01 and type_name == "T":
        text, language = _decode_text(payload)
        return NdefRecord(
            tnf=tnf,
            type=type_name,
            payload=payload,
            text=text,
            language=language,
        )

    if tnf == 0x01 and type_name == "U":
        return NdefRecord(
            tnf=tnf,
            type=type_name,
            payload=payload,
            uri=_decode_uri(payload),
        )

    if tnf == 0x02:
        mime = type_name
        text = None
        if mime.lower().startswith("text/"):
            text = payload.decode("utf-8", errors="replace")
        return NdefRecord(
            tnf=tnf,
            type=type_name,
            payload=payload,
            text=text,
            mime=mime,
        )

    return NdefRecord(tnf=tnf, type=type_name, payload=payload)


def decode_message(message: bytes) -> tuple[NdefRecord, ...]:
    """Decode a complete NDEF message into records."""

    records: list[NdefRecord] = []
    offset = 0
    length = len(message)

    while offset < length:
        header = message[offset]
        offset += 1

        if header & 0x20:
            raise NdefError("chunked_not_supported")

        short_record = bool(header & 0x10)
        id_length_present = bool(header & 0x08)
        tnf = header & 0x07

        if offset >= length:
            raise NdefError("record_truncated")
        type_length = message[offset]
        offset += 1

        if short_record:
            if offset >= length:
                raise NdefError("record_truncated")
            payload_length = message[offset]
            offset += 1
        else:
            if offset + 4 > length:
                raise NdefError("record_truncated")
            payload_length = int.from_bytes(message[offset : offset + 4], "big")
            offset += 4

        id_length = 0
        if id_length_present:
            if offset >= length:
                raise NdefError("record_truncated")
            id_length = message[offset]
            offset += 1

        if offset + type_length + id_length + payload_length > length:
            raise NdefError("record_truncated")

        record_type = message[offset : offset + type_length]
        offset += type_length
        offset += id_length
        payload = message[offset : offset + payload_length]
        offset += payload_length

        records.append(_decode_record(tnf, record_type, payload))

    return tuple(records)


def find_ndef_message(area: bytes) -> bytes:
    """Find the NDEF TLV in a Type 2 data area and return its value."""

    offset = 0
    length = len(area)

    while offset < length:
        tlv_type = area[offset]
        offset += 1

        if tlv_type == 0x00:
            continue
        if tlv_type == 0xFE:
            break

        if offset >= length:
            raise NdefError("tlv_truncated")
        tlv_length = area[offset]
        offset += 1

        if tlv_length == 0xFF:
            if offset + 2 > length:
                raise NdefError("tlv_truncated")
            tlv_length = int.from_bytes(area[offset : offset + 2], "big")
            offset += 2

        if offset + tlv_length > length:
            raise NdefError("tlv_truncated")

        value = area[offset : offset + tlv_length]
        offset += tlv_length

        if tlv_type == 0x03:
            return bytes(value)
        # 0x01 lock control, 0x02 memory control and 0xFD proprietary TLVs
        # are skipped; unknown TLVs are skipped by their declared length.

    raise NdefError("no_ndef")


def parse_type2_memory(memory: bytes) -> NdefData:
    """Parse the capability container and NDEF TLV of a Type 2 tag."""

    if len(memory) < 4:
        raise NdefError("cc_truncated")
    if memory[0] != 0xE1:
        raise NdefError("invalid_cc")
    if memory[1] & 0xF0 != 0x10:
        raise NdefError("unsupported_cc_version")
    if memory[3] & 0xF0:
        raise NdefError("read_protected")

    capacity = min(memory[2] * 8, MAX_NDEF_BYTES)
    area = memory[4 : 4 + capacity]
    if len(area) < capacity:
        raise NdefError("cc_truncated")

    message = find_ndef_message(area)
    records = decode_message(message)

    text = next((record.text for record in records if record.text is not None), None)
    uri = next((record.uri for record in records if record.uri is not None), None)

    return NdefData(records=records, text=text, uri=uri, raw=message)


def ndef_from_memory(memory: bytes) -> NdefData:
    """Parse Type 2 memory and convert errors into an NdefData result."""

    try:
        return parse_type2_memory(memory)
    except NdefError as err:
        return NdefData(error=str(err))
