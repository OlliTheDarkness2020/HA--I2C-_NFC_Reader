"""Tests for the dependency-free Linux GPIO packing helpers."""

from __future__ import annotations

import struct
import sys
from types import SimpleNamespace

import pytest

import custom_components.nfc_reader_i2c.gpio as gpio_module
from custom_components.nfc_reader_i2c.gpio import (
    REQUEST_FD_OFFSET,
    REQUEST_LABEL_OFFSET,
    REQUEST_LINES_OFFSET,
    REQUEST_SIZE,
    GpioError,
    LinuxGpioOutput,
    pack_line_request,
    pack_line_values,
)


def test_pack_line_request() -> None:
    request = pack_line_request((17, 27), active_low=False)

    assert len(request) == REQUEST_SIZE == 364
    offsets = struct.unpack_from("64I", request, 0)
    assert offsets[:2] == (17, 27)
    assert offsets[2] == 0
    assert struct.unpack_from("I", request, 256)[0] == 0x02
    defaults = struct.unpack_from("64B", request, 260)
    assert defaults[:2] == (0, 0)
    label = struct.unpack_from("32s", request, REQUEST_LABEL_OFFSET)[0]
    assert label.rstrip(b"\0") == b"nfc_reader_i2c"
    assert struct.unpack_from("I", request, REQUEST_LINES_OFFSET)[0] == 2
    assert struct.unpack_from("i", request, REQUEST_FD_OFFSET)[0] == -1


def test_gpio_abi_constants() -> None:
    assert gpio_module.GPIO_GET_LINEHANDLE_IOCTL == 0xC16CB403
    assert gpio_module.GPIOHANDLE_SET_LINE_VALUES_IOCTL == 0xC040B409
    assert gpio_module.GPIOHANDLE_REQUEST_OUTPUT == 0x02
    assert REQUEST_SIZE == 364
    assert REQUEST_LABEL_OFFSET == 324
    assert REQUEST_LINES_OFFSET == 356
    assert REQUEST_FD_OFFSET == 360


def test_pack_line_request_active_low() -> None:
    request = pack_line_request((17,), active_low=True)
    defaults = struct.unpack_from("64B", request, 260)
    assert defaults[0] == 1


def test_pack_line_values() -> None:
    data = pack_line_values((17, 27), {17: True, 27: False}, active_low=False)
    assert len(data) == 64
    assert data[0] == 1
    assert data[1] == 0


def test_pack_line_values_active_low() -> None:
    data = pack_line_values((17, 27), {17: True, 27: False}, active_low=True)
    assert data[0] == 0
    assert data[1] == 1


def test_pack_line_request_rejects_empty_and_duplicate() -> None:
    with pytest.raises(GpioError):
        pack_line_request((), active_low=False)
    with pytest.raises(GpioError):
        pack_line_request((17, 17), active_low=False)


def test_linux_output_requests_and_writes_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[int, int, bytes]] = []
    closed: list[int] = []

    def fake_open(path: str, flags: int) -> int:
        assert path == "/dev/gpiochip0"
        return 100

    def fake_close(fd: int) -> None:
        closed.append(fd)

    def fake_ioctl(fd: int, request: int, arg: bytearray) -> int:
        calls.append((fd, request, bytes(arg)))
        if request == gpio_module.GPIO_GET_LINEHANDLE_IOCTL:
            struct.pack_into("i", arg, REQUEST_FD_OFFSET, 101)
        return 0

    monkeypatch.setattr(gpio_module.os, "open", fake_open)
    monkeypatch.setattr(gpio_module.os, "close", fake_close)
    monkeypatch.setitem(sys.modules, "fcntl", SimpleNamespace(ioctl=fake_ioctl))

    output = LinuxGpioOutput(chip=0, active_low=False)
    output.configure((27, 17))
    assert output.pins == (17, 27)

    output.write({17: True, 27: False})
    output.close()

    assert closed == [101, 100]
    assert calls[0][0] == 100
    assert calls[0][1] == gpio_module.GPIO_GET_LINEHANDLE_IOCTL
    assert calls[1][0] == 101
    assert calls[1][1] == gpio_module.GPIOHANDLE_SET_LINE_VALUES_IOCTL
    assert calls[1][2][0] == 1
    assert calls[1][2][1] == 0
