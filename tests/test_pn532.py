"""Tests for PN532 framing and command parsing."""

from __future__ import annotations

import pytest

from custom_components.nfc_reader_i2c import pn532
from custom_components.nfc_reader_i2c.pn532 import (
    ACK,
    PREAMBLE,
    TFI_PN532,
    PassiveTarget,
    Pn532CommandError,
    Pn532FrameError,
    Pn532I2C,
    Pn532TimeoutError,
    parse_passive_target,
)


class FakeTransport:
    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = list(chunks)
        self.writes: list[bytes] = []
        self.reads: list[int] = []

    def write(self, data: bytes) -> None:
        self.writes.append(data)

    def read(self, length: int) -> bytes:
        self.reads.append(length)
        if not self.chunks:
            raise AssertionError(f"no queued read for {length} bytes")
        chunk = self.chunks.pop(0)
        assert len(chunk) == length, f"expected {length} bytes, got {len(chunk)}"
        return chunk


class TimeoutTransport:
    def write(self, data: bytes) -> None:
        pass

    def read(self, length: int) -> bytes:
        return b"\x00" * length


def i2c_read(
    frame: bytes = b"",
    status: int = 0x01,
    read_length: int = pn532.FRAME_BUFFER_SIZE,
) -> bytes:
    """Pad one PN532 response frame to the requested I2C read length."""

    data = bytes([status]) + frame
    assert len(data) <= read_length
    return data.ljust(read_length, b"\x00")


def response_chunks(command: int, data: bytes) -> list[bytes]:
    payload = bytes([(command + 1) & 0xFF]) + data
    length = 1 + len(payload)
    header = PREAMBLE + bytes([length, (-length) & 0xFF, TFI_PN532])
    checksum_data = bytes([TFI_PN532]) + payload
    body = payload + bytes([(-sum(checksum_data)) & 0xFF, 0x00])
    return [
        i2c_read(ACK, read_length=len(ACK) + 1),
        i2c_read(header + body),
    ]


def test_encode_frame() -> None:
    assert Pn532I2C.encode_frame(0x02) == bytes.fromhex("0000ff02fed4022a00")
    assert Pn532I2C.encode_frame(0x14, b"\x01\x14\x01") == bytes.fromhex(
        "0000ff05fbd4140114010200"
    )
    assert Pn532I2C.encode_frame(0x32, b"\x05\xFF\x01\x01") == bytes.fromhex(
        "0000ff06fad43205ff0101f400"
    )


def test_get_firmware_version() -> None:
    transport = FakeTransport(response_chunks(0x02, b"\x32\x01\x06\x07"))
    driver = Pn532I2C(transport)

    assert driver.get_firmware_version() == (0x32, 0x01, 0x06, 0x07)
    assert transport.writes == [Pn532I2C.encode_frame(0x02)]
    assert transport.reads == [len(ACK) + 1, pn532.FRAME_BUFFER_SIZE]


def test_data_read_retries_busy_ready_byte() -> None:
    transport = FakeTransport(
        [
            i2c_read(ACK, status=0, read_length=len(ACK) + 1),
            *response_chunks(0x02, b"\x32\x01\x06\x07"),
        ]
    )
    driver = Pn532I2C(transport)

    assert driver.get_firmware_version() == (0x32, 0x01, 0x06, 0x07)
    assert transport.reads == [
        len(ACK) + 1,
        len(ACK) + 1,
        pn532.FRAME_BUFFER_SIZE,
    ]


def test_data_read_rejects_invalid_ready_byte() -> None:
    transport = FakeTransport(
        [i2c_read(ACK, status=0x02, read_length=len(ACK) + 1)]
    )

    with pytest.raises(Pn532FrameError, match="ready byte"):
        Pn532I2C(transport).get_firmware_version()


def test_set_passive_activation_retries() -> None:
    transport = FakeTransport(response_chunks(0x32, b""))

    Pn532I2C(transport).set_passive_activation_retries()

    assert transport.writes == [
        Pn532I2C.encode_frame(0x32, b"\x05\xFF\x01\x01")
    ]


def test_read_passive_target() -> None:
    data = b"\x01\x01\x44\x00\x00\x04\x04\xA2\xB3\xC4"
    transport = FakeTransport(response_chunks(0x4A, data))

    target = Pn532I2C(transport).read_passive_target()

    assert target == PassiveTarget(
        uid=bytes.fromhex("04a2b3c4"),
        atqa=0x0044,
        sak=0x00,
    )
    assert target is not None
    assert target.uid_hex == "04A2B3C4"


def test_no_passive_target() -> None:
    transport = FakeTransport(response_chunks(0x4A, b"\x00"))
    assert Pn532I2C(transport).read_passive_target() is None


def test_parse_passive_target() -> None:
    data = b"\x01\x01\x44\x00\x00\x04\x04\xA2\xB3\xC4"
    target = parse_passive_target(data)

    assert target is not None
    assert target.uid == bytes.fromhex("04a2b3c4")
    assert target.atqa == 0x0044
    assert target.sak == 0x00


def test_parse_passive_target_rejects_truncated_data() -> None:
    with pytest.raises(Pn532FrameError, match="short"):
        parse_passive_target(b"\x01\x01\x44\x00")

    with pytest.raises(Pn532FrameError, match="truncated"):
        parse_passive_target(b"\x01\x01\x44\x00\x00\x04\x04\xA2")

    with pytest.raises(Pn532FrameError, match="UID length"):
        parse_passive_target(b"\x01\x01\x44\x00\x00\x03\x04\xA2\xB3")

    with pytest.raises(Pn532FrameError, match="UID length"):
        parse_passive_target(b"\x01\x01\x44\x00\x00\x05\x04\xA2\xB3\xC4\xD5")


def test_read_mifare_page() -> None:
    page_data = bytes(range(16))
    transport = FakeTransport(response_chunks(0x40, b"\x00" + page_data))

    assert Pn532I2C(transport).read_mifare_page(4) == page_data
    assert transport.writes == [
        Pn532I2C.encode_frame(0x40, b"\x01\x30\x04")
    ]


def test_read_mifare_page_short_response() -> None:
    transport = FakeTransport(response_chunks(0x40, b"\x00" + b"\x00" * 15))

    with pytest.raises(Pn532FrameError, match="short MiFare"):
        Pn532I2C(transport).read_mifare_page(4)


def test_read_mifare_page_error_status() -> None:
    transport = FakeTransport(response_chunks(0x40, b"\x01"))

    with pytest.raises(Pn532CommandError) as exc_info:
        Pn532I2C(transport).read_mifare_page(4)

    assert exc_info.value.status == 0x01


def test_write_mifare_page() -> None:
    transport = FakeTransport(response_chunks(0x40, b"\x00\x0a"))

    Pn532I2C(transport).write_mifare_page(4, b"\x01\x02\x03\x04")

    assert transport.writes == [
        Pn532I2C.encode_frame(0x40, b"\x01\xa2\x04\x01\x02\x03\x04")
    ]


def test_write_mifare_page_rejects_wrong_length() -> None:
    with pytest.raises(ValueError):
        Pn532I2C(FakeTransport([])).write_mifare_page(4, b"\x01\x02\x03")


def test_write_mifare_page_nak() -> None:
    transport = FakeTransport(response_chunks(0x40, b"\x00\x01"))

    with pytest.raises(Pn532CommandError) as exc_info:
        Pn532I2C(transport).write_mifare_page(4, b"\x00\x00\x00\x00")

    assert exc_info.value.status == 0x01


def test_write_mifare_page_error_status() -> None:
    transport = FakeTransport(response_chunks(0x40, b"\x01\x0a"))

    with pytest.raises(Pn532CommandError) as exc_info:
        Pn532I2C(transport).write_mifare_page(4, b"\x00\x00\x00\x00")

    assert exc_info.value.status == 0x01


def test_write_mifare_page_short_response() -> None:
    transport = FakeTransport(response_chunks(0x40, b"\x00"))

    with pytest.raises(Pn532FrameError, match="acknowledgement"):
        Pn532I2C(transport).write_mifare_page(4, b"\x00\x00\x00\x00")


def test_write_gpio() -> None:
    transport = FakeTransport(response_chunks(0x0E, b"\x00"))

    Pn532I2C(transport).write_gpio(0x04)

    assert transport.writes == [Pn532I2C.encode_frame(0x0E, b"\x04\x00\x00")]


def test_missing_ack() -> None:
    transport = FakeTransport([i2c_read(b"BADBAD", read_length=len(ACK) + 1)])
    driver = Pn532I2C(transport)

    with pytest.raises(Pn532FrameError, match="preamble|ACK"):
        driver.get_firmware_version()


def test_bad_length_checksum() -> None:
    payload = b"\x03\x32\x01\x06\x07"
    header = PREAMBLE + bytes([1 + len(payload), 0x00, TFI_PN532])
    body = payload + bytes(
        [(-sum(bytes([TFI_PN532]) + payload)) & 0xFF, 0x00]
    )
    transport = FakeTransport(
        [i2c_read(ACK, read_length=len(ACK) + 1), i2c_read(header + body)]
    )

    with pytest.raises(Pn532FrameError, match="length checksum"):
        Pn532I2C(transport).get_firmware_version()


def test_bad_data_checksum() -> None:
    payload = b"\x03\x32\x01\x06\x07"
    header = PREAMBLE + bytes([1 + len(payload), (-(1 + len(payload))) & 0xFF, TFI_PN532])
    body = payload + b"\x00\x00"
    transport = FakeTransport(
        [i2c_read(ACK, read_length=len(ACK) + 1), i2c_read(header + body)]
    )

    with pytest.raises(Pn532FrameError, match="data checksum"):
        Pn532I2C(transport).get_firmware_version()


def test_unexpected_response_command() -> None:
    transport = FakeTransport(response_chunks(0x03, b"\x32\x01\x06\x07"))

    with pytest.raises(Pn532FrameError, match="response command"):
        Pn532I2C(transport).get_firmware_version()


def test_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pn532, "ACK_TIMEOUT", 0.01)
    driver = Pn532I2C(TimeoutTransport())

    with pytest.raises(Pn532TimeoutError, match="busy"):
        driver.get_firmware_version()


def test_short_firmware_response() -> None:
    transport = FakeTransport(response_chunks(0x02, b"\x32\x01"))

    with pytest.raises(Pn532FrameError, match="short"):
        Pn532I2C(transport).get_firmware_version()
