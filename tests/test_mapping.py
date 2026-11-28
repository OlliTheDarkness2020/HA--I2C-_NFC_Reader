"""Tests for tag mapping lookup and action variables."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
import sys
import types
from typing import Any

import pytest

from custom_components.nfc_reader_i2c.const import (
    CONF_ACTIONS,
    CONF_ENABLED,
    CONF_NDEF_FILTER,
    SUBTYPE_MAPPING,
)
from custom_components.nfc_reader_i2c.mapping import (
    async_run_mapping,
    build_action_variables,
    find_mapping,
    mapping_matches,
)
from custom_components.nfc_reader_i2c.ndef import NdefData
from custom_components.nfc_reader_i2c.tag import TagScan


@dataclass
class FakeSubentry:
    unique_id: str
    title: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class FakeEntry:
    subentries: list[FakeSubentry]

    def get_subentries_of_type(self, subentry_type: str) -> list[FakeSubentry]:
        assert subentry_type == SUBTYPE_MAPPING
        return self.subentries


def make_mapping(
    uid: str = "04A2B3C4",
    *,
    enabled: bool = True,
    ndef_filter: str = "",
) -> FakeSubentry:
    return FakeSubentry(
        unique_id=uid,
        title="04:A2:B3:C4",
        data={
            "tag_id": uid,
            CONF_ACTIONS: [{"action": "light.turn_on"}],
            CONF_ENABLED: enabled,
            CONF_NDEF_FILTER: ndef_filter,
        },
    )


def scan() -> TagScan:
    return TagScan(
        uid="04A2B3C4",
        uid_bytes=bytes.fromhex("04a2b3c4"),
        atqa=0x0044,
        sak=0x00,
        tag_type="Mifare Ultralight / NTAG",
        timestamp=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
        ndef=NdefData(text="Hello world", uri="https://example.com/a"),
    )


def test_find_mapping_by_uid() -> None:
    mapping = make_mapping()
    entry = FakeEntry([mapping])

    assert find_mapping(entry, "04A2B3C4", None) is mapping


def test_find_mapping_is_case_insensitive_for_subentry_uid() -> None:
    mapping = make_mapping("04a2b3c4")
    entry = FakeEntry([mapping])

    assert find_mapping(entry, "04A2B3C4", None) is mapping


def test_disabled_mapping_is_ignored() -> None:
    entry = FakeEntry([make_mapping(enabled=False)])

    assert find_mapping(entry, "04A2B3C4", None) is None


def test_ndef_filter_matches_text() -> None:
    mapping = make_mapping(ndef_filter="hello")
    assert mapping_matches(mapping, "04A2B3C4", scan().ndef)


def test_ndef_filter_matches_uri() -> None:
    mapping = make_mapping(ndef_filter="EXAMPLE.com")
    assert mapping_matches(mapping, "04A2B3C4", scan().ndef)


def test_ndef_filter_does_not_match() -> None:
    mapping = make_mapping(ndef_filter="nope")
    assert not mapping_matches(mapping, "04A2B3C4", scan().ndef)


def test_ndef_filter_without_ndef_data() -> None:
    mapping = make_mapping(ndef_filter="hello")
    assert not mapping_matches(mapping, "04A2B3C4", None)


def test_unknown_uid() -> None:
    entry = FakeEntry([make_mapping()])
    assert find_mapping(entry, "DEADBEEF", None) is None


def test_invalid_subentry_uid_is_ignored() -> None:
    mapping = make_mapping()
    mapping.unique_id = "not-a-uid"
    entry = FakeEntry([mapping])

    assert find_mapping(entry, "04A2B3C4", None) is None


def test_first_matching_mapping_wins() -> None:
    first = make_mapping(ndef_filter="nope")
    second = make_mapping()
    entry = FakeEntry([first, second])

    assert find_mapping(entry, "04A2B3C4", scan().ndef) is second


def test_build_action_variables() -> None:
    mapping = make_mapping()
    variables = build_action_variables(scan(), mapping)

    assert variables["tag_id"] == "04:A2:B3:C4"
    assert variables["uid"] == "04A2B3C4"
    assert variables["atqa"] == "0x0044"
    assert variables["sak"] == "0x00"
    assert variables["ndef_text"] == "Hello world"
    assert variables["ndef_uri"] == "https://example.com/a"
    assert variables["ndef_size"] == 0
    assert variables["mapped"] is True
    assert variables["mapping"] == "04:A2:B3:C4"


def test_build_action_variables_without_mapping_or_ndef() -> None:
    tag = TagScan(
        uid="04A2B3C4",
        uid_bytes=bytes.fromhex("04a2b3c4"),
        atqa=0x0044,
        sak=0x00,
        tag_type="Mifare Ultralight / NTAG",
        timestamp=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
    )
    variables = build_action_variables(tag, None)

    assert variables["mapped"] is False
    assert variables["mapping"] is None
    assert variables["ndef_text"] is None
    assert variables["ndef_records"] == []
    assert variables["ndef_error"] is None


def test_async_run_mapping_uses_scoped_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mapping actions must receive Home Assistant script run variables."""

    captured: dict[str, Any] = {}

    class FakeContext:
        pass

    class FakeScriptRunVariables(dict[str, Any]):
        @property
        def non_parallel_scope(self) -> Mapping[str, Any]:
            return self

        @classmethod
        def create_top_level(
            cls, initial_data: Mapping[str, Any]
        ) -> FakeScriptRunVariables:
            return cls(initial_data)

    class FakeScript:
        def __init__(
            self,
            hass: Any,
            actions: list[dict[str, Any]],
            name: str,
            domain: str,
            *,
            top_level: bool = True,
        ) -> None:
            captured["actions"] = actions
            captured["name"] = name
            captured["top_level"] = top_level

        async def async_run(
            self,
            *,
            run_variables: FakeScriptRunVariables,
            context: FakeContext,
        ) -> None:
            captured["run_variables"] = run_variables
            captured["context"] = context

    homeassistant = types.ModuleType("homeassistant")
    homeassistant.__path__ = []  # type: ignore[attr-defined]
    helpers = types.ModuleType("homeassistant.helpers")
    helpers.__path__ = []  # type: ignore[attr-defined]
    core = types.ModuleType("homeassistant.core")
    core.Context = FakeContext  # type: ignore[attr-defined]
    script = types.ModuleType("homeassistant.helpers.script")
    script.Script = FakeScript  # type: ignore[attr-defined]
    script_variables = types.ModuleType("homeassistant.helpers.script_variables")
    script_variables.ScriptRunVariables = FakeScriptRunVariables  # type: ignore[attr-defined]

    for module_name, module in (
        ("homeassistant", homeassistant),
        ("homeassistant.helpers", helpers),
        ("homeassistant.core", core),
        ("homeassistant.helpers.script", script),
        ("homeassistant.helpers.script_variables", script_variables),
    ):
        monkeypatch.setitem(sys.modules, module_name, module)

    asyncio.run(
        async_run_mapping(
            object(),
            make_mapping(),
            {"tag_id": "04:A2:B3:C4", "uid": "04A2B3C4"},
        )
    )

    assert captured["top_level"] is False
    assert captured["actions"] == [{"action": "light.turn_on"}]
    run_variables = captured["run_variables"]
    assert isinstance(run_variables, FakeScriptRunVariables)
    assert run_variables["tag_id"] == "04:A2:B3:C4"
    assert run_variables["context"] is captured["context"]
    assert run_variables.non_parallel_scope["uid"] == "04A2B3C4"
