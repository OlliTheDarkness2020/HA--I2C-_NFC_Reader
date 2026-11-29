"""Tests for the HAOS add-on HTTP API and option parsing."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from http.client import HTTPConnection
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "nfc_reader_i2c_bridge"


def _fake_smbus2() -> ModuleType:
    """Minimal smbus2 module so the add-on imports on a test host."""

    module = ModuleType("smbus2")

    class Message:
        def __init__(self, address: int, data: bytes | int, read: bool) -> None:
            self.address = address
            self.read = read
            self.data = data

        @classmethod
        def write(cls, address: int, data: list[int]) -> "Message":
            return cls(address, bytes(data), False)

        @classmethod
        def read(cls, address: int, length: int) -> "Message":
            return cls(address, bytes(length), True)

        def __bytes__(self) -> bytes:
            return bytes(self.data)

    class SMBus:
        def __init__(self, bus: int) -> None:
            self.bus = bus
            self.closed = False

        def i2c_rdwr(self, _message: Message) -> None:
            """Accept a transaction."""

        def close(self) -> None:
            self.closed = True

    module.i2c_msg = Message
    module.SMBus = SMBus
    return module


@pytest.fixture
def addon_bridge(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Load the add-on module with a fake smbus2 dependency."""

    monkeypatch.syspath_prepend(str(ADDON))
    monkeypatch.setitem(sys.modules, "smbus2", _fake_smbus2())
    spec = importlib.util.spec_from_file_location(
        "nfc_reader_i2c_bridge_test",
        ADDON / "bridge.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeI2c:
    """In-memory I2C endpoint."""

    def __init__(self) -> None:
        self.bus_number = 1
        self.address = 36
        self.writes: list[bytes] = []
        self.read_value = b"\x01\x02\x03"

    def write(self, data: bytes) -> None:
        self.writes.append(data)

    def read(self, length: int) -> bytes:
        return self.read_value[:length]


class FakeGpio:
    """In-memory GPIO endpoint."""

    def __init__(self) -> None:
        self.chip = 0
        self.pins: tuple[int, ...] = ()
        self.active_low = False
        self.writes: list[dict[int, bool]] = []

    def configure(self, pins: tuple[int, ...], active_low: bool) -> None:
        self.pins = pins
        self.active_low = active_low

    def write(self, values: dict[int, bool]) -> None:
        self.writes.append(values)

    def close(self) -> None:
        self.pins = ()


@pytest.fixture
def live_bridge(addon_bridge: ModuleType) -> Any:
    """Run the add-on HTTP server with fake hardware."""

    i2c = FakeI2c()
    gpio = FakeGpio()
    state = addon_bridge.BridgeState(i2c, gpio)
    server = addon_bridge.BridgeServer(("127.0.0.1", 0), state)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, i2c, gpio
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _request(
    server: Any,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Send one request to the test server."""

    host, port = server.server_address
    connection = HTTPConnection(host, port, timeout=2)
    body = None if payload is None else json.dumps(payload)
    headers = {} if body is None else {"Content-Type": "application/json"}
    connection.request(method, path, body=body, headers=headers)
    response = connection.getresponse()
    raw = response.read()
    connection.close()
    return response.status, json.loads(raw)


def test_health_and_i2c_endpoints(
    live_bridge: Any,
    addon_bridge: ModuleType,
) -> None:
    """Expose health, write, and read with base64 payloads."""

    server, i2c, _gpio = live_bridge
    status, health = _request(server, "GET", "/health")
    assert status == 200
    assert health == {
        "ok": True,
        "api": 1,
        "version": addon_bridge.VERSION,
        "bus": 1,
        "address": 36,
        "gpio_chip": 0,
    }

    status, result = _request(
        server,
        "POST",
        "/v1/i2c/write",
        {"data": "AP8B"},
    )
    assert status == 200
    assert result == {"ok": True}
    assert i2c.writes == [b"\x00\xff\x01"]

    status, result = _request(server, "POST", "/v1/i2c/read", {"length": 3})
    assert status == 200
    assert result == {"ok": True, "data": "AQID"}


def test_gpio_endpoints(live_bridge: Any) -> None:
    """Configure, write, and close remote GPIO lines."""

    server, _i2c, gpio = live_bridge
    status, result = _request(
        server,
        "POST",
        "/v1/gpio/configure",
        {"pins": [27, 17], "active_low": True},
    )
    assert status == 200
    assert result["pins"] == [17, 27]
    assert gpio.active_low is True

    status, result = _request(
        server,
        "POST",
        "/v1/gpio/write",
        {"values": {"17": True, "27": False}},
    )
    assert status == 200
    assert result == {"ok": True}
    assert gpio.writes == [{17: True, 27: False}]

    status, _result = _request(server, "POST", "/v1/gpio/close", {})
    assert status == 200
    assert gpio.pins == ()


def test_gpio_write_requires_configure(live_bridge: Any) -> None:
    """Reject a write before the line handle exists."""

    server, _i2c, _gpio = live_bridge
    status, result = _request(
        server,
        "POST",
        "/v1/gpio/write",
        {"values": {"17": True}},
    )
    assert status == 400
    assert result["ok"] is False


def test_invalid_payloads_are_rejected(live_bridge: Any) -> None:
    """Reject malformed base64 and out-of-range read lengths."""

    server, _i2c, _gpio = live_bridge
    status, _ = _request(server, "POST", "/v1/i2c/write", {"data": "!"})
    assert status == 400
    status, _ = _request(server, "POST", "/v1/i2c/read", {"length": 0})
    assert status == 400
    status, _ = _request(
        server,
        "POST",
        "/v1/gpio/configure",
        {"pins": [17, 17]},
    )
    assert status == 400


def test_hardware_errors_return_503(live_bridge: Any) -> None:
    """Map hardware exceptions to a retryable server error."""

    server, i2c, _gpio = live_bridge

    def fail(_data: bytes) -> None:
        raise OSError("bus failure")

    i2c.write = fail
    status, result = _request(
        server,
        "POST",
        "/v1/i2c/write",
        {"data": "AQ=="},
    )
    assert status == 503
    assert result["ok"] is False


def test_load_options(addon_bridge: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """Read the Supervisor options file and validate device paths."""

    payload = {
        "text": json.dumps(
            {
                "device": "/dev/i2c-3",
                "address": 37,
                "gpio_device": "/dev/gpiochip4",
            }
        )
    }

    class FakePath:
        def __init__(self, _value: str) -> None:
            pass

        def __truediv__(self, _other: str) -> "FakePath":
            return self

        def read_text(self, encoding: str) -> str:
            return payload["text"]

    monkeypatch.setattr(addon_bridge, "Path", FakePath)
    assert addon_bridge._load_options() == {
        "bus": 3,
        "address": 37,
        "gpio_chip": 4,
    }

    payload["text"] = json.dumps({"device": "/dev/i2c-1", "address": 7})
    with pytest.raises(ValueError):
        addon_bridge._load_options()
