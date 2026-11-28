"""Minimal PN532 I2C protocol implementation.

The implementation only uses the commands needed by this integration:
firmware version, SAM configuration, passive target polling, MiFare page
reads and writes and GPIO writes. It deliberately has no dependency on Home Assistant
so the framing and parsing logic can be unit tested.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Final, Protocol

from .const import ACK_TIMEOUT, SCAN_TIMEOUT

ACK: Final = b"\x00\x00\xff\x00\xff\x00"
PREAMBLE: Final = b"\x00\x00\xff"
TFI_HOST: Final = 0xD4
TFI_PN532: Final = 0xD5

# A PN532 I2C read returns the ready byte plus the complete response frame.
# The host has to keep reading until the frame is complete; stopping after the
# header would leave the PN532 waiting and it would report busy indefinitely.
# All commands used by this integration return fewer than 64 bytes. The
# buffer must still be large enough to hold the complete frame in one read.
FRAME_BUFFER_SIZE: Final = 64
BUS_FREE_TIME: Final = 0.005

CMD_GET_FIRMWARE_VERSION: Final = 0x02
CMD_SAM_CONFIGURATION: Final = 0x14
CMD_IN_DATA_EXCHANGE: Final = 0x40
CMD_IN_LIST_PASSIVE_TARGET: Final = 0x4A
CMD_RF_CONFIGURATION: Final = 0x32
CMD_WRITE_GPIO: Final = 0x0E

# MiFare command bytes inside InDataExchange.
MIFARE_CMD_WRITE: Final = 0xA2
MIFARE_ACK: Final = 0x0A
WRITE_PAGE_SIZE: Final = 4


class Pn532Error(Exception):
    """Base class for PN532 errors."""


class Pn532TimeoutError(Pn532Error):
    """Raised when the PN532 does not answer in time."""


class Pn532FrameError(Pn532Error):
    """Raised when a PN532 frame is malformed."""


class Pn532CommandError(Pn532Error):
    """Raised when a PN532 command reports a failure status."""

    def __init__(self, command: int, status: int) -> None:
        """Initialize the error."""

        self.command = command
        self.status = status
        super().__init__(f"PN532 command 0x{command:02X} failed with status 0x{status:02X}")


class Transport(Protocol):
    """The byte transport used by the PN532 protocol."""

    def write(self, data: bytes) -> None:
        """Write bytes to the device."""

    def read(self, length: int) -> bytes:
        """Read exactly length bytes from the device."""


@dataclass(frozen=True, slots=True)
class PassiveTarget:
    """A passive NFC target reported by InListPassiveTarget."""

    uid: bytes
    atqa: int
    sak: int

    @property
    def uid_hex(self) -> str:
        """Return the UID as uppercase hexadecimal."""

        return self.uid.hex().upper()


def parse_passive_target(data: bytes) -> PassiveTarget | None:
    """Parse the data portion of an InListPassiveTarget response."""

    if not data:
        raise Pn532FrameError("empty InListPassiveTarget response")
    if data[0] == 0:
        return None
    if len(data) < 6:
        raise Pn532FrameError("short InListPassiveTarget response")

    uid_length = data[5]
    if uid_length not in (4, 7, 10):
        raise Pn532FrameError(f"invalid UID length {uid_length}")
    if len(data) < 6 + uid_length:
        raise Pn532FrameError("truncated UID in InListPassiveTarget response")

    # SENS_RES is transmitted least significant byte first. Combine it into
    # the conventional ATQA value (for example 0x0044 for NTAG).
    atqa = (data[3] << 8) | data[2]
    sak = data[4]
    return PassiveTarget(bytes(data[6 : 6 + uid_length]), atqa, sak)


class Pn532I2C:
    """Drive a PN532 over an abstract byte transport."""

    def __init__(self, transport: Transport) -> None:
        """Initialize the driver."""

        self._transport = transport

    @staticmethod
    def encode_frame(command: int, params: bytes = b"") -> bytes:
        """Encode a host-to-PN532 frame including checksums."""

        data = bytes([TFI_HOST, command]) + params
        length = len(data)
        lcs = (-length) & 0xFF
        dcs = (-sum(data)) & 0xFF
        return PREAMBLE + bytes([length, lcs]) + data + bytes([dcs, 0x00])

    def get_firmware_version(self) -> tuple[int, int, int, int]:
        """Return IC, version, revision and support level."""

        data = self._call(CMD_GET_FIRMWARE_VERSION)
        if len(data) < 4:
            raise Pn532FrameError("short GetFirmwareVersion response")
        return data[0], data[1], data[2], data[3]

    def sam_configuration(self) -> None:
        """Put the PN532 into normal mode."""

        # Normal mode, timeout 0x14 (20 x 50 ms, only relevant in virtual
        # card mode), IRQ enabled. This is the value used by the reference
        # PN532 libraries.
        self._call(CMD_SAM_CONFIGURATION, b"\x01\x14\x01")

    def set_passive_activation_retries(self, retries: int = 0x01) -> None:
        """Limit how often InListPassiveTarget tries to activate a target.

        The PN532 default is 0xFF, which waits forever for a tag. A finite
        value lets a polling loop receive a "no target" response.
        """

        self._call(
            CMD_RF_CONFIGURATION,
            bytes([0x05, 0xFF, 0x01, retries & 0xFF]),
        )

    def read_passive_target(self) -> PassiveTarget | None:
        """Poll for one passive 106 kbps Type A target."""

        data = self._call(CMD_IN_LIST_PASSIVE_TARGET, b"\x01\x00", timeout=SCAN_TIMEOUT)
        return parse_passive_target(data)

    def read_mifare_page(self, page: int) -> bytes:
        """Read four pages (16 bytes) starting at a MiFare page."""

        data = self._call(
            CMD_IN_DATA_EXCHANGE,
            bytes([0x01, 0x30, page & 0xFF]),
        )
        if not data:
            raise Pn532FrameError("empty MiFare read response")
        if data[0] != 0x00:
            raise Pn532CommandError(CMD_IN_DATA_EXCHANGE, data[0])
        if len(data) < 17:
            raise Pn532FrameError("short MiFare read response")
        return data[1:17]

    def write_mifare_page(self, page: int, data: bytes) -> None:
        """Write four bytes to one MiFare page."""

        if len(data) != WRITE_PAGE_SIZE:
            raise ValueError("MiFare page writes take exactly 4 bytes")

        payload = bytes([0x01, MIFARE_CMD_WRITE, page & 0xFF]) + bytes(data)
        result = self._call(CMD_IN_DATA_EXCHANGE, payload)
        if not result:
            raise Pn532FrameError("empty MiFare write response")
        if result[0] != 0x00:
            raise Pn532CommandError(CMD_IN_DATA_EXCHANGE, result[0])
        if len(result) < 2:
            raise Pn532FrameError("short MiFare write acknowledgement")
        if result[1] != MIFARE_ACK:
            raise Pn532CommandError(CMD_IN_DATA_EXCHANGE, result[1])

    def write_gpio(self, p3: int, p7: int = 0, i0i1: int = 0) -> None:
        """Write the PN532 P3/P7 GPIO ports."""

        data = self._call(
            CMD_WRITE_GPIO,
            bytes([p3 & 0xFF, p7 & 0xFF, i0i1 & 0xFF]),
        )
        if data and data[0] != 0x00:
            raise Pn532CommandError(CMD_WRITE_GPIO, data[0])

    def _call(
        self,
        command: int,
        params: bytes = b"",
        *,
        timeout: float = 1.0,
    ) -> bytes:
        """Send a command, check the ACK and return the response data."""

        frame = self.encode_frame(command, params)
        time.sleep(BUS_FREE_TIME)
        self._transport.write(frame)

        ack = self._read_ack(ACK_TIMEOUT)
        if ack != ACK:
            raise Pn532FrameError("missing PN532 ACK")

        response = self._read_frame(timeout)
        if len(response) < 7:
            raise Pn532FrameError("short PN532 response")
        if response[5] != TFI_PN532:
            raise Pn532FrameError("unexpected PN532 direction")
        if response[6] != ((command + 1) & 0xFF):
            raise Pn532FrameError("unexpected PN532 response command")

        return response[7:-2]

    def _read_ack(self, timeout: float) -> bytes:
        """Read the six-byte ACK in one transaction, including the ready byte."""

        deadline = time.monotonic() + timeout
        payload = self._read_ready_payload(deadline, len(ACK) + 1, "ACK")
        if payload[:6] != ACK:
            raise Pn532FrameError("missing PN532 ACK")
        return ACK

    def _read_frame(self, timeout: float) -> bytes:
        """Read one complete PN532 response frame."""

        deadline = time.monotonic() + timeout
        payload = self._read_ready_payload(deadline, FRAME_BUFFER_SIZE, "frame")

        if len(payload) < 6:
            raise Pn532FrameError("short PN532 frame")
        if payload[:3] != PREAMBLE:
            raise Pn532FrameError("invalid PN532 preamble")

        length = payload[3]
        if (length + payload[4]) & 0xFF:
            raise Pn532FrameError("invalid PN532 length checksum")
        if payload[5] not in (TFI_HOST, TFI_PN532):
            raise Pn532FrameError("invalid PN532 frame identifier")

        frame_length = length + 7
        if len(payload) < frame_length:
            raise Pn532FrameError("truncated PN532 frame")
        frame = payload[:frame_length]
        if frame[-1] != 0x00:
            raise Pn532FrameError("missing PN532 postamble")
        if (sum(frame[5:-2]) + frame[-2]) & 0xFF:
            raise Pn532FrameError("invalid PN532 data checksum")
        return frame

    def _read_ready_payload(
        self,
        deadline: float,
        read_length: int,
        label: str,
    ) -> bytes:
        """Read one transaction and return the payload after the ready byte.

        The PN532 only releases its I2C buffer after the complete response has
        been read. Reading just the header and then starting a second
        transaction leaves the device busy, so response reads ask for a buffer
        large enough to hold the complete frame in one transaction.
        """

        last_state = "no response"
        while True:
            # The PN532 datasheet requires at least 5 ms between a STOP and the
            # next START condition.
            time.sleep(BUS_FREE_TIME)
            try:
                data = self._transport.read(read_length)
            except OSError as err:
                last_state = f"I2C error: {err}"
            else:
                if data:
                    status = data[0]
                    if status & 0x01:
                        return data[1:]
                    if status != 0x00:
                        raise Pn532FrameError(
                            f"unexpected PN532 ready byte 0x{status:02X}"
                        )
                    last_state = "busy (0x00)"
                else:
                    last_state = "empty read"
            if time.monotonic() >= deadline:
                raise Pn532TimeoutError(
                    f"PN532 did not become ready for {label} ({last_state})"
                )
