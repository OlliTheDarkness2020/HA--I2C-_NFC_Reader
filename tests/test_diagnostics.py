"""Tests for the diagnostics redaction."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
import json
import sys
import types
from typing import Any

from custom_components.nfc_reader_i2c.ndef import NdefData, NdefRecord
from custom_components.nfc_reader_i2c.tag import TagScan

REDACTED = "**REDACTED**"
UID = "04A2B3C4"
FORMATTED_UID = "04:A2:B3:C4"


def _redact(data: Any, to_redact: set[str]) -> Any:
    """Mirror Home Assistant async_redact_data for the local test bootstrap."""

    if not isinstance(data, (Mapping, list)):
        return data
    if isinstance(data, list):
        return [_redact(item, to_redact) for item in data]

    result = {**data}
    for key, value in result.items():
        if value is None:
            continue
        if isinstance(value, str) and not value:
            continue
        if key in to_redact:
            result[key] = REDACTED
        elif isinstance(value, Mapping):
            result[key] = _redact(value, to_redact)
        elif isinstance(value, list):
            result[key] = [_redact(item, to_redact) for item in value]
    return result


homeassistant = types.ModuleType("homeassistant")
homeassistant.__path__ = []  # type: ignore[attr-defined]
components = types.ModuleType("homeassistant.components")
components.__path__ = []  # type: ignore[attr-defined]
diagnostics_component = types.ModuleType("homeassistant.components.diagnostics")
diagnostics_component.REDACTED = REDACTED  # type: ignore[attr-defined]
diagnostics_component.async_redact_data = _redact  # type: ignore[attr-defined]
config_entries = types.ModuleType("homeassistant.config_entries")
config_entries.ConfigEntry = object  # type: ignore[attr-defined]
core = types.ModuleType("homeassistant.core")
core.HomeAssistant = object  # type: ignore[attr-defined]
core.callback = lambda func: func  # type: ignore[attr-defined]
sys.modules["homeassistant"] = homeassistant
sys.modules["homeassistant.components"] = components
sys.modules["homeassistant.components.diagnostics"] = diagnostics_component
sys.modules["homeassistant.config_entries"] = config_entries
sys.modules["homeassistant.core"] = core

from custom_components.nfc_reader_i2c.diagnostics import (  # noqa: E402
    async_get_config_entry_diagnostics,
)


@dataclass
class FakeSubentry:
    unique_id: str
    title: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class FakeEntry:
    data: dict[str, Any]
    options: dict[str, Any]
    subentries: list[FakeSubentry]
    runtime_data: Any

    def get_subentries_of_type(self, subentry_type: str) -> list[FakeSubentry]:
        assert subentry_type == "mapping"
        return self.subentries


@dataclass
class FakeRuntime:
    manager: Any
    firmware: tuple[int, int, int, int] = (1, 2, 3, 4)


@dataclass
class FakeManager:
    last_scan: TagScan | None
    recent_uids: list[str]
    last_mapping: str | None
    connected: bool = True
    firmware_version: str = "1.2"


def make_scan() -> TagScan:
    return TagScan(
        uid=UID,
        uid_bytes=bytes.fromhex(UID.lower()),
        atqa=0x0044,
        sak=0x00,
        tag_type="Mifare Ultralight / NTAG",
        timestamp=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
        ndef=NdefData(
            records=(
                NdefRecord(
                    tnf=1,
                    type="T",
                    payload=b"secret-payload",
                    text="secret-text",
                    language="de",
                    uri="https://example.com/?token=secret",
                ),
            ),
            text="secret-text",
            uri="https://example.com/?token=secret",
            raw=b"secret-raw",
        ),
    )


def make_entry(*, with_data: bool) -> FakeEntry:
    if not with_data:
        return FakeEntry(
            data={"connection": "direct", "bus": 1, "address": 36},
            options={"debug": False},
            subentries=[],
            runtime_data=FakeRuntime(
                manager=FakeManager(last_scan=None, recent_uids=[], last_mapping=None)
            ),
        )

    mapping = FakeSubentry(
        unique_id=UID,
        title=FORMATTED_UID,
        data={
            "tag_id": UID,
            "enabled": True,
            "ndef_filter": "secret-filter",
            "actions": [
                {
                    "action": "notify.mobile_app",
                    "data": {"message": "secret-action"},
                }
            ],
        },
    )
    return FakeEntry(
        data={"connection": "direct", "bus": 1, "address": 36},
        options={"debug": False},
        subentries=[mapping],
        runtime_data=FakeRuntime(
            manager=FakeManager(
                last_scan=make_scan(),
                recent_uids=[UID],
                last_mapping=FORMATTED_UID,
            )
        ),
    )


def test_diagnostics_redacts_actions_uids_and_ndef() -> None:
    result = asyncio.run(async_get_config_entry_diagnostics(None, make_entry(with_data=True)))

    mapping = result["mappings"][0]
    assert mapping["actions"] == REDACTED
    assert mapping["unique_id"] == REDACTED
    assert mapping["title"] == REDACTED
    assert mapping["ndef_filter"] == REDACTED
    assert mapping["enabled"] is True

    assert result["last_mapping"] == REDACTED
    assert result["recent_uids"] == REDACTED

    scan = result["last_scan"]
    assert scan["uid"] == REDACTED
    assert scan["tag_id"] == REDACTED
    assert scan["uid_bytes"] == REDACTED
    assert scan["tag_type"] == "Mifare Ultralight / NTAG"
    assert scan["atqa"] == "0x0044"
    assert scan["sak"] == "0x00"

    ndef = scan["ndef"]
    assert ndef["text"] == REDACTED
    assert ndef["uri"] == REDACTED
    assert ndef["raw_hex"] == REDACTED
    assert ndef["size"] == len(b"secret-raw")
    assert ndef["error"] is None

    record = ndef["records"][0]
    assert record["text"] == REDACTED
    assert record["uri"] == REDACTED
    assert record["payload_hex"] == REDACTED
    assert record["type"] == "T"

    assert result["firmware"] == {"raw": [1, 2, 3, 4], "version": "1.2"}
    assert result["connected"] is True
    assert result["entry"]["data"]["bus"] == 1

    serialized = json.dumps(result)
    for secret in (
        "secret-action",
        "secret-filter",
        "secret-text",
        "secret-raw",
        "secret-payload",
        "token=secret",
        UID,
        FORMATTED_UID,
    ):
        assert secret not in serialized


def test_diagnostics_without_scan_or_mappings() -> None:
    result = asyncio.run(async_get_config_entry_diagnostics(None, make_entry(with_data=False)))

    assert result["last_scan"] is None
    assert result["last_mapping"] is None
    assert result["recent_uids"] == REDACTED
    assert result["mappings"] == []
    assert result["entry"]["data"]["bus"] == 1
