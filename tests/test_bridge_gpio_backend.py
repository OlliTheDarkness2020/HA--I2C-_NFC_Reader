"""Tests for the GPIO backend shipped inside the HAOS add-on."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]

# Offsets and ioctl numbers from linux/gpio.h. The kernel parses the 364-byte
# gpiohandle_request with consumer_label at 324 and lines at 356; the numbers
# below must never be taken from the module under test.
KERNEL_GET_LINEHANDLE_IOCTL = 0xC16CB403
KERNEL_SET_LINE_VALUES_IOCTL = 0xC040B409
KERNEL_REQUEST_OUTPUT = 0x02
KERNEL_REQUEST_FLAGS = 256
KERNEL_REQUEST_DEFAULT_VALUES = 260
KERNEL_REQUEST_LABEL = 324
KERNEL_REQUEST_LINES = 356
KERNEL_REQUEST_FD = 360
KERNEL_REQUEST_SIZE = 364
KERNEL_VALUES_SIZE = 64


def _load_module(name: str, relative_path: str) -> ModuleType:
    """Load a GPIO module by path, without importing its package."""

    path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_backend() -> ModuleType:
    """Load the add-on GPIO module without importing its HTTP server."""

    return _load_module("nfc_reader_i2c_bridge_gpio", "nfc_reader_i2c_bridge/gpio_backend.py")


def _load_integration_gpio() -> ModuleType:
    """Load the integration GPIO module without importing Home Assistant."""

    return _load_module(
        "nfc_reader_i2c_gpio",
        "custom_components/nfc_reader_i2c/gpio.py",
    )


def test_addon_gpio_backend_matches_kernel_abi() -> None:
    """Pack exactly the structure and ioctl numbers the kernel expects."""

    backend = _load_backend()
    request = backend.pack_line_request((17, 27), active_low=False)

    assert len(request) == KERNEL_REQUEST_SIZE
    assert backend.GPIO_GET_LINEHANDLE_IOCTL == KERNEL_GET_LINEHANDLE_IOCTL
    assert backend.GPIOHANDLE_SET_LINE_VALUES_IOCTL == KERNEL_SET_LINE_VALUES_IOCTL
    assert struct.unpack_from("I", request, KERNEL_REQUEST_FLAGS)[0] == KERNEL_REQUEST_OUTPUT
    assert struct.unpack_from("I", request, KERNEL_REQUEST_LINES)[0] == 2
    assert struct.unpack_from("i", request, KERNEL_REQUEST_FD)[0] == -1
    assert (
        struct.unpack_from("32s", request, KERNEL_REQUEST_LABEL)[0].rstrip(b"\x00")
        == b"nfc_reader_i2c_bridge"
    )
    assert list(struct.unpack_from("2I", request, 0)) == [17, 27]
    assert len(backend.pack_line_values((17,), {17: True}, False)) == KERNEL_VALUES_SIZE


def test_addon_and_integration_pack_the_same_request() -> None:
    """Both implementations must produce one and the same kernel request."""

    backend = _load_backend()
    gpio = _load_integration_gpio()
    pins = (17, 27)

    addon_request = backend.pack_line_request(pins, active_low=True)
    integration_request = gpio.pack_line_request(pins, active_low=True)

    # The consumer labels differ on purpose; everything else must be identical.
    tail = KERNEL_REQUEST_LABEL + 32
    assert addon_request[:KERNEL_REQUEST_LABEL] == integration_request[:KERNEL_REQUEST_LABEL]
    assert addon_request[tail:] == integration_request[tail:]
    values = {17: True, 27: False}
    assert backend.pack_line_values(pins, values, True) == gpio.pack_line_values(
        pins, values, True
    )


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
        if request == KERNEL_GET_LINEHANDLE_IOCTL:
            struct.pack_into("i", arg, KERNEL_REQUEST_FD, 201)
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
    assert calls[0][1] == KERNEL_GET_LINEHANDLE_IOCTL
    assert calls[1][1] == KERNEL_SET_LINE_VALUES_IOCTL
    assert calls[1][2][0] == 0
    assert calls[1][2][1] == 1