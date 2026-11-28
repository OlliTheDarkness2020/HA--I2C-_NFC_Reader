"""Direct Linux GPIO output for Raspberry Pi feedback.

The implementation talks to the GPIO character device with the legacy line
handle ioctl ABI. This keeps the integration free of additional Python
dependencies; the Home Assistant Core container only needs access to
`/dev/gpiochipN`.
"""

from __future__ import annotations

import os
import struct
from collections.abc import Mapping
from contextlib import suppress

# linux/gpio.h: GPIO_GET_LINEHANDLE_IOCTL and GPIOHANDLE_SET_LINE_VALUES_IOCTL
# for the 364-byte gpiohandle_request and 64-byte gpiohandle_data structures.
# In gpiohandle_request, consumer_label starts at 324 and lines at 356.
GPIO_GET_LINEHANDLE_IOCTL = 0xC16CB403
GPIOHANDLE_SET_LINE_VALUES_IOCTL = 0xC040B409
GPIOHANDLE_REQUEST_OUTPUT = 0x02
GPIOHANDLE_MAX_LINES = 64
REQUEST_LABEL_OFFSET = 324
REQUEST_LINES_OFFSET = 356
REQUEST_FD_OFFSET = 360
REQUEST_SIZE = 364
VALUES_SIZE = 64

_REQUEST_LABEL = b"nfc_reader_i2c"


class GpioError(OSError):
    """Raised when a GPIO line cannot be configured or written."""


def pack_line_request(pins: tuple[int, ...], active_low: bool) -> bytes:
    """Pack a gpiohandle_request for the given output lines."""

    if not pins:
        raise GpioError("At least one GPIO pin is required")
    if len(pins) > GPIOHANDLE_MAX_LINES:
        raise GpioError("Too many GPIO pins requested")
    if len(set(pins)) != len(pins):
        raise GpioError("GPIO pins must be unique")

    request = bytearray(REQUEST_SIZE)
    offsets = list(pins) + [0] * (GPIOHANDLE_MAX_LINES - len(pins))
    struct.pack_into("64I", request, 0, *offsets)
    struct.pack_into("I", request, 256, GPIOHANDLE_REQUEST_OUTPUT)
    # Start with the outputs inactive so a reconfigure does not blip the
    # buzzer or LED. With active-low wiring, inactive means HIGH.
    inactive = 1 if active_low else 0
    struct.pack_into("64B", request, 260, *([inactive] * GPIOHANDLE_MAX_LINES))
    struct.pack_into("32s", request, REQUEST_LABEL_OFFSET, _REQUEST_LABEL)
    struct.pack_into("I", request, REQUEST_LINES_OFFSET, len(pins))
    struct.pack_into("i", request, REQUEST_FD_OFFSET, -1)
    return bytes(request)


def pack_line_values(
    pins: tuple[int, ...],
    values: Mapping[int, bool],
    active_low: bool,
) -> bytes:
    """Pack gpiohandle_data for the requested pins."""

    data = bytearray(VALUES_SIZE)
    for index, pin in enumerate(pins):
        logical = bool(values.get(pin, False))
        data[index] = int(not logical if active_low else logical)
    return bytes(data)


class LinuxGpioOutput:
    """Own one Linux GPIO line handle and drive active-high/low outputs."""

    def __init__(self, chip: int = 0, active_low: bool = False) -> None:
        """Initialize the output without opening the chip."""

        self.chip = chip
        self.active_low = active_low
        self._chip_fd: int | None = None
        self._line_fd: int | None = None
        self._pins: tuple[int, ...] = ()

    @property
    def pins(self) -> tuple[int, ...]:
        """Return the currently requested BCM lines."""

        return self._pins

    def configure(self, pins: tuple[int, ...]) -> None:
        """Request the given BCM lines as outputs."""

        requested = tuple(sorted(set(pins)))
        if requested == self._pins and self._line_fd is not None:
            return
        self.close()
        if not requested:
            return

        import fcntl  # Imported lazily so the module also imports on Windows.

        path = f"/dev/gpiochip{self.chip}"
        chip_fd = os.open(path, os.O_RDWR | getattr(os, "O_CLOEXEC", 0))
        try:
            request = bytearray(pack_line_request(requested, self.active_low))
            fcntl.ioctl(chip_fd, GPIO_GET_LINEHANDLE_IOCTL, request)
            line_fd = struct.unpack_from("i", request, REQUEST_FD_OFFSET)[0]
            if line_fd < 0:
                raise GpioError(f"GPIO chip {path} returned no line handle")
        except OSError as err:
            with suppress(OSError):
                os.close(chip_fd)
            raise GpioError(
                f"Could not request GPIO lines {requested} on {path}: {err}"
            ) from err

        self._chip_fd = chip_fd
        self._line_fd = line_fd
        self._pins = requested

    def write(self, values: Mapping[int, bool]) -> None:
        """Set the requested lines to the given logical values."""

        if self._line_fd is None:
            raise GpioError("GPIO lines are not configured")

        import fcntl

        data = bytearray(pack_line_values(self._pins, values, self.active_low))
        try:
            fcntl.ioctl(self._line_fd, GPIOHANDLE_SET_LINE_VALUES_IOCTL, data)
        except OSError as err:
            raise GpioError(
                f"Could not write GPIO lines {self._pins}: {err}"
            ) from err

    def close(self) -> None:
        """Release the line handle and chip."""

        line_fd, self._line_fd = self._line_fd, None
        chip_fd, self._chip_fd = self._chip_fd, None
        self._pins = ()
        for fd in (line_fd, chip_fd):
            if fd is not None:
                with suppress(OSError):
                    os.close(fd)
