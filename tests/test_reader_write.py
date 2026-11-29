"""Tests for the manager write flow."""

from __future__ import annotations

import asyncio
import sys
import types
from typing import Any

import pytest

# The unit test environment intentionally contains only pytest.  Home Assistant
# and smbus2 are stubbed so the pure-Python reader manager can be exercised.
if "homeassistant" not in sys.modules:
    homeassistant = types.ModuleType("homeassistant")
    homeassistant.__path__ = []  # type: ignore[attr-defined]
    config_entries = types.ModuleType("homeassistant.config_entries")
    config_entries.ConfigEntry = object  # type: ignore[attr-defined]
    core = types.ModuleType("homeassistant.core")
    core.HomeAssistant = object  # type: ignore[attr-defined]
    core.callback = lambda func: func  # type: ignore[attr-defined]
    sys.modules["homeassistant"] = homeassistant
    sys.modules["homeassistant.config_entries"] = config_entries
    sys.modules["homeassistant.core"] = core

if "smbus2" not in sys.modules:
    smbus2 = types.ModuleType("smbus2")
    smbus2.SMBus = object  # type: ignore[attr-defined]
    smbus2.i2c_msg = object  # type: ignore[attr-defined]
    sys.modules["smbus2"] = smbus2

from custom_components.nfc_reader_i2c.ndef import parse_type2_memory  # noqa: E402
from custom_components.nfc_reader_i2c.ndef_write import NdefWriteError  # noqa: E402
from custom_components.nfc_reader_i2c.pn532 import (  # noqa: E402
    PassiveTarget,
    Pn532CommandError,
)
from custom_components.nfc_reader_i2c.reader import NfcReaderManager  # noqa: E402

def async_test(func):
    """Run an async test without pytest-asyncio."""

    def wrapper() -> None:
        asyncio.run(func())

    return wrapper


TAG_ID = "04A1B2C3"
OTHER_ID = "04FFFFFFFF"
CAPACITY = 144


class FakeHass:
    """Minimal Home Assistant surface used by the manager."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}

    async def async_add_executor_job(self, func, *args):
        return func(*args)


class FakeEntry:
    """Minimal config entry surface used by the manager."""

    entry_id = "entry"
    options: dict[str, Any] = {}
    data = {"bus": 1, "address": 36}


class FakeTransport:
    """Transport that is already open."""

    is_open = True

    def open(self) -> None:
        pass

    def close(self) -> None:
        pass


class FakePn532:
    """In-memory Type 2 tag."""

    def __init__(
        self,
        *,
        area: bytes | None = None,
        target: PassiveTarget | None | object = ...,
        fail_page: int | None = None,
        corrupt: bool = False,
        capacity: int = CAPACITY,
    ) -> None:
        self.capacity = capacity
        self.memory = bytearray(256 * 4)
        self.memory[12:16] = bytes([0xE1, 0x10, capacity // 8, 0x00])
        self.memory[16 : 16 + capacity] = (area or b"\x00" * capacity)[:capacity]
        self.target = (
            PassiveTarget(uid=bytes.fromhex(TAG_ID), atqa=0x0044, sak=0x00)
            if target is ...
            else target
        )
        self.fail_page = fail_page
        self.corrupt = corrupt
        self.writes: list[tuple[int, bytes]] = []

    def read_passive_target(self) -> PassiveTarget | None:
        return self.target  # type: ignore[return-value]

    def read_mifare_page(self, page: int) -> bytes:
        return bytes(self.memory[page * 4 : page * 4 + 16])

    def write_mifare_page(self, page: int, data: bytes) -> None:
        if self.fail_page == page:
            raise Pn532CommandError(0x40, 0x05)
        stored = data
        if self.corrupt and page == 4:
            stored = bytes([data[0] ^ 0xFF]) + data[1:]
        self.writes.append((page, stored))
        self.memory[page * 4 : page * 4 + 4] = stored


def make_manager(pn532: FakePn532) -> NfcReaderManager:
    manager = NfcReaderManager(FakeHass(), FakeEntry())  # type: ignore[arg-type]
    manager.transport = FakeTransport()  # type: ignore[assignment]
    manager.pn532 = pn532  # type: ignore[assignment]
    return manager


def read_ndef(memory: bytearray, capacity: int = CAPACITY) -> Any:
    return parse_type2_memory(bytes(memory[12 : 12 + 4 + capacity]))


@async_test
async def test_write_text_success_and_presence_suppression() -> None:
    pn532 = FakePn532()
    manager = make_manager(pn532)

    result = await manager.async_write_tag(
        tag_id=TAG_ID,
        text="Hallo",
        language="de",
        timeout=1,
    )

    assert result["tag_id"] == TAG_ID
    assert result["verified"] is True
    assert result["dry_run"] is False
    assert pn532.writes
    assert read_ndef(pn532.memory).text == "Hallo"
    assert manager._presence.present_uid == TAG_ID


@async_test
async def test_dry_run_does_not_write() -> None:
    pn532 = FakePn532()
    manager = make_manager(pn532)

    result = await manager.async_write_tag(
        tag_id=TAG_ID,
        uri="https://example.com",
        timeout=1,
        dry_run=True,
    )

    assert result["dry_run"] is True
    assert result["verified"] is False
    assert pn532.writes == []
    assert bytes(pn532.memory[16 : 16 + CAPACITY]) == b"\x00" * CAPACITY


@async_test
async def test_wrong_tag_is_rejected() -> None:
    pn532 = FakePn532(
        target=PassiveTarget(uid=bytes.fromhex(OTHER_ID), atqa=0x0044, sak=0x00)
    )
    manager = make_manager(pn532)

    with pytest.raises(NdefWriteError) as exc_info:
        await manager.async_write_tag(tag_id=TAG_ID, text="Hallo", timeout=0.01)

    assert exc_info.value.code == "wrong_tag"
    assert pn532.writes == []


@async_test
async def test_missing_tag_times_out() -> None:
    manager = make_manager(FakePn532(target=None))

    with pytest.raises(NdefWriteError) as exc_info:
        await manager.async_write_tag(tag_id=TAG_ID, text="Hallo", timeout=0.01)

    assert exc_info.value.code == "tag_not_found"


@async_test
async def test_non_type2_tag_is_rejected() -> None:
    pn532 = FakePn532(
        target=PassiveTarget(uid=bytes.fromhex(TAG_ID), atqa=0x0004, sak=0x08)
    )
    manager = make_manager(pn532)

    with pytest.raises(NdefWriteError) as exc_info:
        await manager.async_write_tag(tag_id=TAG_ID, text="Hallo", timeout=1)

    assert exc_info.value.code == "unsupported_tag_type"
    assert pn532.writes == []


@async_test
async def test_write_failure_reports_partial_pages() -> None:
    pn532 = FakePn532(fail_page=5)
    manager = make_manager(pn532)

    with pytest.raises(NdefWriteError) as exc_info:
        await manager.async_write_tag(tag_id=TAG_ID, text="x" * 40, timeout=1)

    assert exc_info.value.code == "write_failed"
    assert exc_info.value.pages_written == 1
    assert [page for page, _ in pn532.writes] == [4]


@async_test
async def test_verification_failure_is_reported() -> None:
    pn532 = FakePn532(corrupt=True)
    manager = make_manager(pn532)

    with pytest.raises(NdefWriteError) as exc_info:
        await manager.async_write_tag(tag_id=TAG_ID, text="Hallo", timeout=1)

    assert exc_info.value.code == "verification_failed"
    assert exc_info.value.pages_written > 0


@async_test
async def test_write_max_capacity_tag_uses_last_page() -> None:
    pn532 = FakePn532(capacity=1008)
    manager = make_manager(pn532)

    result = await manager.async_write_tag(
        tag_id=TAG_ID,
        text="x" * 992,
        timeout=1,
    )

    assert result["verified"] is True
    assert result["padded_bytes"] == 1008
    assert pn532.writes[-1][0] == 255
    assert read_ndef(pn532.memory, 1008).text == "x" * 992


@async_test
async def test_invalid_payload_is_rejected_before_tag_wait() -> None:
    manager = make_manager(FakePn532())

    with pytest.raises(NdefWriteError) as exc_info:
        await manager.async_write_tag(tag_id=TAG_ID, timeout=1)

    assert exc_info.value.code == "payload_ambiguous"


@async_test
async def test_invalid_uid_is_rejected() -> None:
    manager = make_manager(FakePn532())

    with pytest.raises(NdefWriteError) as exc_info:
        await manager.async_write_tag(tag_id="1234", text="Hallo", timeout=1)

    assert exc_info.value.code == "tag_id_invalid"