"""I2C transport for the PN532 on Linux."""

from __future__ import annotations

import smbus2


class SmbusTransport:
    """Byte transport backed by an I2C slave address via smbus2."""

    def __init__(self, bus: int, address: int) -> None:
        """Initialize the transport."""

        self._bus_number = bus
        self._address = address
        self._bus: smbus2.SMBus | None = None

    @property
    def is_open(self) -> bool:
        """Return whether the bus is open."""

        return self._bus is not None

    def open(self) -> None:
        """Open the I2C bus."""

        if self._bus is None:
            self._bus = smbus2.SMBus(self._bus_number)

    def close(self) -> None:
        """Close the I2C bus."""

        bus = self._bus
        self._bus = None
        if bus is not None:
            try:
                bus.close()
            except OSError:
                pass

    def write(self, data: bytes) -> None:
        """Write bytes to the PN532."""

        if self._bus is None:
            raise OSError("I2C bus is not open")
        message = smbus2.i2c_msg.write(self._address, list(data))
        self._bus.i2c_rdwr(message)

    def read(self, length: int) -> bytes:
        """Read bytes from the PN532."""

        if self._bus is None:
            raise OSError("I2C bus is not open")
        message = smbus2.i2c_msg.read(self._address, length)
        self._bus.i2c_rdwr(message)
        return bytes(message)
