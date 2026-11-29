"""Home Assistant OS add-on that bridges PN532 I2C and Raspberry Pi GPIO."""

from __future__ import annotations

import base64
import binascii
import json
import logging
import os
import re
import signal
import socket
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import smbus2

from gpio_backend import GpioError, LinuxGpioOutput

VERSION = "0.2.2"
API_VERSION = 1
PORT = 8765
MAX_BODY = 8192
MAX_READ = 1024
MAX_WRITE = 512
MAX_GPIO_PIN = 31

_LOGGER = logging.getLogger("nfc_reader_i2c_bridge")
_I2C_DEVICE = re.compile(r"^/dev/i2c-(\d+)$")
_GPIO_DEVICE = re.compile(r"^/dev/gpiochip(\d+)$")


class BridgeRequestError(ValueError):
    """Raised for an invalid HTTP request."""


class GpioNotConfigured(BridgeRequestError):
    """Raised when a GPIO write arrives before configure."""


def _load_options() -> dict[str, Any]:
    """Read the add-on options written by the Supervisor."""

    path = Path(os.environ.get("DATA_DIR", "/data")) / "options.json"
    try:
        options = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise ValueError(f"Could not read add-on options from {path}: {err}") from err
    if not isinstance(options, dict):
        raise ValueError("Add-on options must be a JSON object")

    device = str(options.get("device", "/dev/i2c-1")).strip()
    match = _I2C_DEVICE.fullmatch(device)
    if match is None:
        raise ValueError("device must look like /dev/i2c-1")

    try:
        address = int(options.get("address", 36))
    except (TypeError, ValueError) as err:
        raise ValueError("address must be an integer") from err
    if not 8 <= address <= 119:
        raise ValueError("address must be between 8 and 119")

    gpio_device = str(options.get("gpio_device", "/dev/gpiochip0")).strip()
    gpio_match = _GPIO_DEVICE.fullmatch(gpio_device)
    if gpio_match is None:
        raise ValueError("gpio_device must look like /dev/gpiochip0")

    return {
        "bus": int(match.group(1)),
        "address": address,
        "gpio_chip": int(gpio_match.group(1)),
    }


class I2cBridge:
    """Synchronous PN532 I2C transactions for the HTTP handler."""

    def __init__(self, bus_number: int, address: int) -> None:
        """Open the configured I2C bus."""

        self.bus_number = bus_number
        self.address = address
        self._bus = smbus2.SMBus(bus_number)
        self._lock = threading.Lock()

    def write(self, data: bytes) -> None:
        """Write one I2C frame."""

        if not 0 < len(data) <= MAX_WRITE:
            raise BridgeRequestError(f"Write length must be 1..{MAX_WRITE}")
        message = smbus2.i2c_msg.write(self.address, list(data))
        with self._lock:
            self._bus.i2c_rdwr(message)

    def read(self, length: int) -> bytes:
        """Read one I2C frame."""

        if not 0 < length <= MAX_READ:
            raise BridgeRequestError(f"Read length must be 1..{MAX_READ}")
        message = smbus2.i2c_msg.read(self.address, length)
        with self._lock:
            self._bus.i2c_rdwr(message)
        return bytes(message)

    def close(self) -> None:
        """Close the I2C bus."""

        try:
            self._bus.close()
        except OSError:
            pass


class GpioBridge:
    """Own the add-on GPIO line handle and serialize access."""

    def __init__(self, chip: int) -> None:
        """Initialize without requesting lines."""

        self.chip = chip
        self._output = LinuxGpioOutput(chip=chip)
        self._lock = threading.Lock()

    @property
    def pins(self) -> tuple[int, ...]:
        """Return the currently requested BCM pins."""

        return self._output.pins

    def configure(self, pins: tuple[int, ...], active_low: bool) -> None:
        """Replace the line handle with the requested output lines."""

        requested = tuple(sorted(set(pins)))
        with self._lock:
            self._output.close()
            self._output = LinuxGpioOutput(
                chip=self.chip,
                active_low=active_low,
            )
            self._output.configure(requested)

    def write(self, values: dict[int, bool]) -> None:
        """Write logical values to the requested lines."""

        with self._lock:
            if not self._output.pins:
                raise GpioNotConfigured("GPIO lines are not configured")
            self._output.write(values)

    def close(self) -> None:
        """Release the line handle."""

        with self._lock:
            self._output.close()


class BridgeState:
    """Shared I2C/GPIO state exposed by the HTTP server."""

    def __init__(self, i2c: I2cBridge, gpio: GpioBridge) -> None:
        """Store the hardware objects."""

        self.i2c = i2c
        self.gpio = gpio

    def health(self) -> dict[str, Any]:
        """Return the health document used by the integration."""

        return {
            "ok": True,
            "api": API_VERSION,
            "version": VERSION,
            "bus": self.i2c.bus_number,
            "address": self.i2c.address,
            "gpio_chip": self.gpio.chip,
        }


class BridgeServer(ThreadingHTTPServer):
    """HTTP server with a reference to the hardware state."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], state: BridgeState) -> None:
        """Create the server and attach the state."""

        super().__init__(address, BridgeHandler)
        self.state = state


class BridgeHandler(BaseHTTPRequestHandler):
    """Minimal JSON API for I2C transactions and GPIO writes."""

    protocol_version = "HTTP/1.1"
    server: BridgeServer

    def log_message(self, format: str, *args: Any) -> None:
        """Route request logs through the add-on logger."""

        _LOGGER.debug("%s - %s", self.address_string(), format % args)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        """Send one JSON response."""

        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        """Read and validate a JSON object request body."""

        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise BridgeRequestError("Content-Length is required")
        try:
            length = int(raw_length)
        except ValueError as err:
            raise BridgeRequestError("Invalid Content-Length") from err
        if not 0 < length <= MAX_BODY:
            raise BridgeRequestError(f"Body must be 1..{MAX_BODY} bytes")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise BridgeRequestError("Incomplete request body")
        try:
            payload = json.loads(raw)
        except ValueError as err:
            raise BridgeRequestError("Request body is not valid JSON") from err
        if not isinstance(payload, dict):
            raise BridgeRequestError("Request body must be a JSON object")
        return payload

    def do_GET(self) -> None:
        """Return health information."""

        path = urlsplit(self.path).path
        if path == "/health":
            self._send_json(200, self.server.state.health())
            return
        self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        """Dispatch one API request."""

        path = urlsplit(self.path).path
        try:
            payload = self._read_json()
            result = self._dispatch(path, payload)
        except BridgeRequestError as err:
            self._send_json(400, {"ok": False, "error": str(err)})
            return
        except (OSError, GpioError) as err:
            _LOGGER.warning("Hardware request %s failed: %s", path, err)
            self._send_json(503, {"ok": False, "error": str(err)})
            return
        except Exception:
            _LOGGER.exception("Unexpected bridge error for %s", path)
            self._send_json(500, {"ok": False, "error": "Internal bridge error"})
            return
        self._send_json(200, result)

    def _dispatch(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate and execute one known endpoint."""

        if path == "/v1/i2c/write":
            data = self._decode_base64(payload.get("data"))
            self.server.state.i2c.write(data)
            return {"ok": True}

        if path == "/v1/i2c/read":
            length = self._int_field(payload, "length", 1, MAX_READ)
            return {
                "ok": True,
                "data": base64.b64encode(
                    self.server.state.i2c.read(length)
                ).decode("ascii"),
            }

        if path == "/v1/gpio/configure":
            pins = self._gpio_pins(payload.get("pins"))
            active_low = payload.get("active_low", False)
            if not isinstance(active_low, bool):
                raise BridgeRequestError("active_low must be a boolean")
            self.server.state.gpio.configure(pins, active_low)
            return {"ok": True, "pins": list(pins), "active_low": active_low}

        if path == "/v1/gpio/write":
            values = self._gpio_values(payload.get("values"))
            configured = set(self.server.state.gpio.pins)
            if not configured:
                raise GpioNotConfigured("GPIO lines are not configured")
            if set(values) != configured:
                raise BridgeRequestError("values must match the configured pins")
            self.server.state.gpio.write(values)
            return {"ok": True}

        if path == "/v1/gpio/close":
            self.server.state.gpio.close()
            return {"ok": True}

        raise BridgeRequestError("Unknown endpoint")

    @staticmethod
    def _decode_base64(value: Any) -> bytes:
        """Decode a required base64 string."""

        if not isinstance(value, str):
            raise BridgeRequestError("data must be a base64 string")
        try:
            data = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as err:
            raise BridgeRequestError("data is not valid base64") from err
        return data

    @staticmethod
    def _int_field(
        payload: dict[str, Any],
        key: str,
        minimum: int,
        maximum: int,
    ) -> int:
        """Read a bounded integer field."""

        value = payload.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            raise BridgeRequestError(f"{key} must be an integer")
        if not minimum <= value <= maximum:
            raise BridgeRequestError(
                f"{key} must be between {minimum} and {maximum}"
            )
        return value

    @staticmethod
    def _gpio_pins(value: Any) -> tuple[int, ...]:
        """Validate a list of BCM output pins."""

        if not isinstance(value, list) or not value:
            raise BridgeRequestError("pins must be a non-empty array")
        if len(value) > MAX_GPIO_PIN + 1:
            raise BridgeRequestError("Too many GPIO pins")
        pins: list[int] = []
        for pin in value:
            if isinstance(pin, bool) or not isinstance(pin, int):
                raise BridgeRequestError("pins must contain integers")
            if not 0 <= pin <= MAX_GPIO_PIN:
                raise BridgeRequestError(f"GPIO pin {pin} is out of range")
            pins.append(pin)
        if len(set(pins)) != len(pins):
            raise BridgeRequestError("pins must be unique")
        return tuple(sorted(pins))

    @staticmethod
    def _gpio_values(value: Any) -> dict[int, bool]:
        """Validate a map of BCM pins to booleans."""

        if not isinstance(value, dict) or not value:
            raise BridgeRequestError("values must be a non-empty object")
        values: dict[int, bool] = {}
        for raw_pin, raw_value in value.items():
            try:
                pin = int(raw_pin)
            except (TypeError, ValueError) as err:
                raise BridgeRequestError("values keys must be integers") from err
            if not 0 <= pin <= MAX_GPIO_PIN:
                raise BridgeRequestError(f"GPIO pin {pin} is out of range")
            if not isinstance(raw_value, bool):
                raise BridgeRequestError("values must be booleans")
            values[pin] = raw_value
        return values


def _supervisor_json(
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Call the Supervisor API with the add-on token."""

    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        _LOGGER.warning("SUPERVISOR_TOKEN is unavailable; discovery is disabled")
        return None
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"http://supervisor{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        raw = response.read()
    if not raw:
        return None
    result = json.loads(raw)
    return result if isinstance(result, dict) else None


def _announce() -> None:
    """Tell the Supervisor about this bridge, retrying during Core startup."""

    for attempt in range(5):
        try:
            info = _supervisor_json("GET", "/addons/self/info")
            if info is None:
                return
            data = info.get("data")
            details = data if isinstance(data, dict) else info
            hostname = str(details.get("hostname") or socket.gethostname())
            config = {
                "host": hostname,
                "port": PORT,
                "url": f"http://{hostname}:{PORT}",
                "version": VERSION,
            }
            _supervisor_json(
                "POST",
                "/discovery",
                {"service": "nfc_reader_i2c", "config": config},
            )
            _LOGGER.info("Announced NFC bridge at %s", config["url"])
            return
        except (OSError, urllib.error.URLError, ValueError) as err:
            _LOGGER.warning("Bridge discovery attempt %s failed: %s", attempt + 1, err)
            time.sleep(2)


def main() -> None:
    """Run the bridge server."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        options = _load_options()
        i2c = I2cBridge(options["bus"], options["address"])
        gpio = GpioBridge(options["gpio_chip"])
        state = BridgeState(i2c, gpio)
        server = BridgeServer(("0.0.0.0", PORT), state)
    except (OSError, ValueError) as err:
        _LOGGER.error("Cannot start NFC bridge: %s", err)
        raise SystemExit(1) from err

    stop_event = threading.Event()

    def _stop(_signum: int, _frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    server_thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.2},
        name="nfc-reader-i2c-http",
        daemon=True,
    )
    server_thread.start()
    threading.Thread(target=_announce, name="nfc-reader-i2c-discovery", daemon=True).start()
    _LOGGER.info(
        "NFC bridge listening on 0.0.0.0:%s (I2C bus %s, address 0x%02X, GPIO chip %s)",
        PORT,
        options["bus"],
        options["address"],
        options["gpio_chip"],
    )

    try:
        while not stop_event.wait(1.0):
            pass
    finally:
        server.shutdown()
        server.server_close()
        gpio.close()
        i2c.close()
        _LOGGER.info("NFC bridge stopped")


if __name__ == "__main__":
    main()
