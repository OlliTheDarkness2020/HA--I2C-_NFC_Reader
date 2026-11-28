"""Tag data models and helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .ndef import NdefData

_UID_SEPARATORS = re.compile(r"[\s:\-]")
_UID_PATTERN = re.compile(r"[0-9A-F]+")
_UID_LENGTHS = (8, 14, 20)


class InvalidUidError(ValueError):
    """Raised when a tag UID is not valid."""


def normalize_uid(value: str) -> str:
    """Normalize a UID to uppercase hexadecimal without separators."""

    if not isinstance(value, str):
        raise InvalidUidError("uid_not_a_string")
    compact = _UID_SEPARATORS.sub("", value).upper()
    if not compact or not _UID_PATTERN.fullmatch(compact):
        raise InvalidUidError("uid_invalid_characters")
    if len(compact) not in _UID_LENGTHS:
        raise InvalidUidError("uid_invalid_length")
    return compact


def format_uid(uid: str) -> str:
    """Format a compact UID as colon-separated bytes."""

    compact = normalize_uid(uid)
    return ":".join(compact[i : i + 2] for i in range(0, len(compact), 2))


def uid_from_bytes(uid_bytes: bytes) -> str:
    """Convert raw UID bytes to the compact representation."""

    return uid_bytes.hex().upper()


def classify_tag(atqa: int, sak: int) -> str:
    """Return a human-readable tag type from ATQA and SAK."""

    if sak == 0x00:
        return "Mifare Ultralight / NTAG"
    if sak == 0x08:
        return "Mifare Classic 1K"
    if sak == 0x09:
        return "Mifare Mini"
    if sak == 0x18:
        return "Mifare Classic 4K"
    if sak == 0x20:
        return "ISO 14443-4 (DESFire / JavaCard)"
    if sak == 0x28:
        return "SmartMX"
    if sak & 0x20:
        return "ISO 14443-4"
    return "ISO 14443-A"


def is_type2(atqa: int, sak: int) -> bool:
    """Return whether the tag can be read as an NFC Forum Type 2 tag."""

    return sak == 0x00


@dataclass(frozen=True, slots=True)
class TagScan:
    """A tag detected by the reader."""

    uid: str
    uid_bytes: bytes
    atqa: int
    sak: int
    tag_type: str
    timestamp: datetime
    ndef: NdefData | None = None

    def as_dict(self, *, include_raw: bool = False) -> dict[str, Any]:
        """Return a JSON-serializable representation."""

        result: dict[str, Any] = {
            "uid": self.uid,
            "tag_id": format_uid(self.uid),
            "atqa": f"0x{self.atqa:04X}",
            "sak": f"0x{self.sak:02X}",
            "tag_type": self.tag_type,
            "timestamp": self.timestamp.isoformat(),
            "ndef": self.ndef.as_dict(include_raw=include_raw) if self.ndef else None,
        }
        if include_raw:
            result["uid_bytes"] = self.uid_bytes.hex().upper()
        return result
