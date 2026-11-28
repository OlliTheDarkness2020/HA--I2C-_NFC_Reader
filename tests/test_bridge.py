"""Tests for the HTTP bridge client and remote GPIO output."""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from custom_components.nfc_reader_i2c.bridge import (
    BridgeError,
    BridgeGpioOutput,
    BridgeTransport,
    bridge_unique_id,
    normalize_bridge_url,
)


class BridgeTestServer(ThreadingHTTPServer):
    """HTTP server with recorded requests and adjustable responses."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), BridgeTestHandler)
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []
        self.fail_paths: set[str] = set()
        self.health_ok = True
        self.read_data = b"\x01\x02\x03"


class BridgeTestHandler(BaseHTTPRequestHandler):
    """Small stand-in for the add-on API."""

    protocol_version = "HTTP/1.1"
    server: BridgeTestServer

    def log_message(self, format: str, *args: Any) -> None:
        """Silence test server logging."""

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(length))

    def do_GET(self) -> None:
        """Serve health information."""

        self.server.calls.append(("GET", self.path, None))
        if self.path == "/health":
            self._send(
                200,
                {
                    "ok": self.server.health_ok,
                    "api": 1,
                    "bus": 1,
                    "address": 36,
                    "gpio_chip": 0,
                },
            )
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:
        """Serve the bridge endpoints."""

        payload = self._read_body()
        self.server.calls.append(("POST", self.path, payload))
        if self.path in self.server.fail_paths:
            self._send(503, {"ok": False, "error": "hardware failure"})
            return
        if self.path == "/v1/i2c/write":
            self._send(200, {"ok": True})
            return
        if self.path == "/v1/i2c/read":
            self._send(
                200,
                {
                    "ok": True,
                    "data": base64.b64encode(
                        self.server.read_data[: int(payload["length"])]
                    ).decode("ascii"),
                },
            )
            return
        if self.path in (
            "/v1/gpio/configure",
            "/v1/gpio/write",
            "/v1/gpio/close",
        ):
            self._send(200, {"ok": True})
            return
        self._send(404, {"ok": False, "error": "not found"})


@pytest.fixture
def bridge_server() -> BridgeTestServer:
    """Run one HTTP test server for a test."""

    server = BridgeTestServer()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _url(server: BridgeTestServer) -> str:
    """Return the base URL of the test server."""
    host, port = server.server_address
    return f"http://{host}:{port}"


def test_normalize_bridge_url() -> None:
    """Accept common URL spellings and reject paths and credentials."""

    assert normalize_bridge_url("host:8765") == "http://host:8765"
    assert normalize_bridge_url("http://host:8765/") == "http://host:8765"
    assert normalize_bridge_url("https://host") == "https://host:443"
    assert normalize_bridge_url("http://[::1]:8765") == "http://[::1]:8765"

    for value in (
        "",
        "ftp://host",
        "http://host/path",
        "http://host?query=1",
        "http://user:pass@host",
    ):
        with pytest.raises(ValueError):
            normalize_bridge_url(value)


def test_normalized_url_has_stable_unique_id() -> None:
    """Use host and port as the config entry identity."""

    assert bridge_unique_id("http://host:8765") == "bridge_host_8765"


def test_transport_health_write_and_read(bridge_server: BridgeTestServer) -> None:
    """Run the PN532 byte transport against the fake bridge."""

    transport = BridgeTransport(_url(bridge_server))
    transport.open()
    assert transport.is_open is True

    transport.write(b"\x00\xff\x01")
    assert transport.read(3) == b"\x01\x02\x03"
    transport.close()
    assert transport.is_open is False

    write_calls = [
        call for call in bridge_server.calls if call[:2] == ("POST", "/v1/i2c/write")
    ]
    assert write_calls[0][2] == {
        "data": base64.b64encode(b"\x00\xff\x01").decode("ascii")
    }


def test_transport_reports_short_read(bridge_server: BridgeTestServer) -> None:
    """Reject a bridge response that is shorter than requested."""

    bridge_server.read_data = b"\x01"
    transport = BridgeTransport(_url(bridge_server))
    transport.open()
    with pytest.raises(BridgeError):
        transport.read(3)
    assert transport.is_open is False


def test_transport_rejects_http_error(bridge_server: BridgeTestServer) -> None:
    """Turn a bridge hardware failure into an OSError-compatible error."""

    bridge_server.fail_paths.add("/v1/i2c/write")
    transport = BridgeTransport(_url(bridge_server))
    transport.open()
    with pytest.raises(BridgeError, match="503"):
        transport.write(b"\x01")
    assert transport.is_open is False


def test_remote_gpio_configure_write_and_close(bridge_server: BridgeTestServer) -> None:
    """Mirror the local GPIO interface through the bridge API."""

    gpio = BridgeGpioOutput(_url(bridge_server), active_low=True)
    assert gpio.pins == ()
    with pytest.raises(BridgeError):
        gpio.write({17: True})

    gpio.configure((27, 17))
    assert gpio.pins == (17, 27)
    gpio.write({17: True, 27: False})
    gpio.write({17: False})
    gpio.close()

    configure = [
        call for call in bridge_server.calls if call[:2] == ("POST", "/v1/gpio/configure")
    ][0][2]
    assert configure == {
        "pins": [17, 27],
        "active_low": True,
    }

    writes = [
        call for call in bridge_server.calls if call[:2] == ("POST", "/v1/gpio/write")
    ]
    assert writes[0][2] == {"values": {"17": True, "27": False}}
    assert writes[1][2] == {"values": {"17": False, "27": False}}
    assert any(
        call[:2] == ("POST", "/v1/gpio/close") for call in bridge_server.calls
    )


def test_remote_gpio_recovers_after_failed_write(
    bridge_server: BridgeTestServer,
) -> None:
    """Drop the cached line handle when the add-on rejects a write."""

    gpio = BridgeGpioOutput(_url(bridge_server))
    gpio.configure((17,))
    bridge_server.fail_paths.add("/v1/gpio/write")
    with pytest.raises(BridgeError):
        gpio.write({17: True})
    assert gpio.pins == ()
    gpio.close()


def test_open_fails_when_health_is_false(bridge_server: BridgeTestServer) -> None:
    """Do not mark the transport open without a healthy bridge."""

    bridge_server.health_ok = False
    transport = BridgeTransport(_url(bridge_server))
    with pytest.raises(BridgeError, match="health"):
        transport.open()
    assert transport.is_open is False
