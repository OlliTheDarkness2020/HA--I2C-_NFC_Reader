"""Tests for the GPIO backend shipped inside the HAOS add-on."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_backend() -> ModuleType:
    """Load the add-on GPIO module without importing its HTTP server."""

    path = ROOT / "nfc_reader_i2c_bridge" / "gpio_backend.py"
    spec = importlib.util.spec_from_file_location("nfc_reader_i2c_bridge_gpio", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_addon_gpio_backend_uses_its_own_request_label() -> None:
    """Keep the add-on line handle identifiable in gpioinfo."""

    backend = _load_backend()
    request = backend.pack_line_request((17, 27), active_low=False)
    label = struct.unpack_from("32s", request, 328)[0]
    assert label.rstrip(b"\x00") == b"nfc_reader_i2c_bridge"
    assert struct.unpack_from("i", request, backend.REQUEST_FD_OFFSET)[0] == -1


def test_addon_gpio_backend_requests_and_writes_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Drive the add-on backend through the same ioctl ABI as the integration."""

    backend = _load_backend()
    calls: list[tuple[int, int, bytes]] = []
    closed: list[int] = []

    def fake_open(path: str, flags: int) -> int:
        assert path == "/dev/gpiochip4"
        return 200

    def fake_close(fd: int) -> None:
        closed.append(fd)

    def fake_ioctl(fd: int, request: int, arg: bytearray) -> int:
        calls.append((fd, request, bytes(arg)))
        if request == backend.GPIO_GET_LINEHANDLE_IOCTL:
            struct.pack_into("i", arg, backend.REQUEST_FD_OFFSET, 201)
        return 0

    monkeypatch.setattr(backend.os, "open", fake_open)
    monkeypatch.setattr(backend.os, "close", fake_close)
    monkeypatch.setitem(sys.modules, "fcntl", SimpleNamespace(ioctl=fake_ioctl))

    output = backend.LinuxGpioOutput(chip=4, active_low=True)
    output.configure((27, 17))
    output.write({17: True, 27: False})
    output.close()

    assert output.pins == ()
    assert closed == [201, 200]
    assert calls[0][1] == backend.GPIO_GET_LINEHANDLE_IOCTL
    assert calls[1][1] == backend.GPIOHANDLE_SET_LINE_VALUES_IOCTL
    assert calls[1][2][0] == 0
    assert calls[1][2][1] == 1
