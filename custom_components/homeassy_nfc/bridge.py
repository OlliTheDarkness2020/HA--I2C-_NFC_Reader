"""HTTP client helpers for the HAOS I2C and GPIO bridge."""

from __future__ import annotations

import base64
import binascii
import http.client
import json
import threading
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from .const import DEFAULT_BRIDGE_PORT, DEFAULT_BRIDGE_TIMEOUT

_MAX_READ = 1024
_MAX_WRITE = 512


class BridgeError(OSError):
    """Raised when the bridge cannot complete a request."""


def normalize_bridge_url(url: str) -> str:
    """Normalize and validate a bridge base URL."""

    value = str(url).strip()
    if not value:
        raise ValueError("Bridge URL is empty")
    if "://" not in value:
        value = f"http://{value}"

    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Bridge URL must use http or https")
    if not parsed.hostname:
        raise ValueError("Bridge URL has no host")
    if parsed.username or parsed.password:
        raise ValueError("Bridge URL must not contain credentials")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("Bridge URL must not contain a path or query")

    try:
        port = parsed.port
    except ValueError as err:
        raise ValueError("Bridge URL has an invalid port") from err
    if port is None:
        port = 443 if parsed.scheme == "https" else DEFAULT_BRIDGE_PORT

    host = parsed.hostname
    if ":" in host:
        host = f"[{host}]"
    return f"{parsed.scheme}://{host}:{port}"


def bridge_unique_id(url: str) -> str:
    """Return a stable unique id for a normalized bridge URL."""

    parsed = urlsplit(url)
    return f"bridge_{parsed.hostname}_{parsed.port}"


class BridgeClient:
    """Persistent HTTP/1.1 client for one bridge add-on."""

    def __init__(self, url: str, timeout: float = DEFAULT_BRIDGE_TIMEOUT) -> None:
        """Initialize the client without opening a connection."""

        self.base_url = normalize_bridge_url(url)
        parsed = urlsplit(self.base_url)
        self._scheme = parsed.scheme
        self._host = parsed.hostname or ""
        self._port = parsed.port or DEFAULT_BRIDGE_PORT
        self._timeout = float(timeout)
        self._connection: http.client.HTTPConnection | None = None
        self._lock = threading.Lock()

    @property
    def is_open(self) -> bool:
        """Return whether a reusable HTTP connection is present."""

        return self._connection is not None

    def _close_locked(self) -> None:
        """Close the connection while the lock is held."""

        connection, self._connection = self._connection, None
        if connection is not None:
            try:
                connection.close()
            except OSError:
                pass

    def close(self) -> None:
        """Close the persistent connection."""

        with self._lock:
            self._close_locked()

    def _new_connection(self) -> http.client.HTTPConnection:
        """Create a connection for the configured scheme."""

        if self._scheme == "https":
            return http.client.HTTPSConnection(
                self._host,
                self._port,
                timeout=self._timeout,
            )
        return http.client.HTTPConnection(
            self._host,
            self._port,
            timeout=self._timeout,
        )

    def request(
        self,
        method: str,
        path: str,
        payload: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send one JSON request and return a JSON object."""

        body: bytes | None = None
        headers = {
            "Accept": "application/json",
            "Connection": "keep-alive",
        }
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"

        with self._lock:
            try:
                if self._connection is None:
                    self._connection = self._new_connection()
                self._connection.request(method, path, body=body, headers=headers)
                response = self._connection.getresponse()
                raw = response.read()
                status = response.status
                if response.will_close:
                    self._close_locked()
            except (OSError, http.client.HTTPException) as err:
                self._close_locked()
                raise BridgeError(f"Bridge request failed: {err}") from err

        if status >= 300:
            message = raw.decode("utf-8", "replace")[:300]
            try:
                parsed = json.loads(raw)
            except (TypeError, ValueError):
                parsed = None
            if isinstance(parsed, dict):
                message = str(parsed.get("error") or parsed.get("detail") or message)
            raise BridgeError(f"Bridge returned HTTP {status}: {message}")

        if not raw:
            return {}
        try:
            result = json.loads(raw)
        except (TypeError, ValueError) as err:
            raise BridgeError("Bridge returned invalid JSON") from err
        if not isinstance(result, dict):
            raise BridgeError("Bridge returned a non-object JSON value")
        return result

    def get(self, path: str) -> dict[str, Any]:
        """Send a GET request."""

        return self.request("GET", path)

    def post(self, path: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Send a POST request."""

        return self.request("POST", path, payload)


class BridgeTransport:
    """Transport implementation backed by the bridge add-on."""

    def __init__(self, url: str, timeout: float = DEFAULT_BRIDGE_TIMEOUT) -> None:
        """Initialize the transport."""

        self._client = BridgeClient(url, timeout=timeout)
        self._open = False

    @property
    def base_url(self) -> str:
        """Return the normalized bridge URL."""

        return self._client.base_url

    @property
    def is_open(self) -> bool:
        """Return whether the bridge health check succeeded."""

        return self._open

    def open(self) -> None:
        """Check the bridge health endpoint and keep a connection open."""

        if self._open:
            return
        try:
            health = self._client.get("/health")
        except BridgeError:
            self._client.close()
            raise
        if health.get("ok") is not True:
            self._client.close()
            raise BridgeError("Bridge health check failed")
        self._open = True

    def close(self) -> None:
        """Close the bridge connection."""

        self._open = False
        self._client.close()

    def _request(self, path: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Send a request and drop the connection on failure."""

        if not self._open:
            raise BridgeError("Bridge transport is not open")
        try:
            return self._client.post(path, payload)
        except BridgeError:
            self._open = False
            self._client.close()
            raise

    def write(self, data: bytes) -> None:
        """Write bytes to the PN532 over the bridge."""

        if not 0 < len(data) <= _MAX_WRITE:
            raise BridgeError(f"Bridge write length must be 1..{_MAX_WRITE}")
        encoded = base64.b64encode(data).decode("ascii")
        try:
            result = self._request("/v1/i2c/write", {"data": encoded})
            if result.get("ok") is not True:
                raise BridgeError("Bridge did not acknowledge the I2C write")
        except BridgeError:
            self._open = False
            self._client.close()
            raise

    def read(self, length: int) -> bytes:
        """Read exactly length bytes from the PN532 over the bridge."""

        requested = int(length)
        if not 0 < requested <= _MAX_READ:
            raise BridgeError(f"Bridge read length must be 1..{_MAX_READ}")
        try:
            result = self._request("/v1/i2c/read", {"length": requested})
            encoded = result.get("data")
            if not isinstance(encoded, str):
                raise BridgeError("Bridge read response has no data")
            try:
                data = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError) as err:
                raise BridgeError("Bridge read response is not valid base64") from err
            if len(data) != requested:
                raise BridgeError(
                    f"Bridge returned {len(data)} bytes, expected {requested}"
                )
            return data
        except BridgeError:
            self._open = False
            self._client.close()
            raise


class BridgeGpioOutput:
    """Remote Raspberry Pi GPIO output backed by the bridge add-on."""

    def __init__(self, url: str, active_low: bool = False) -> None:
        """Initialize the output without requesting lines."""

        self._client = BridgeClient(url)
        self.active_low = bool(active_low)
        self._pins: tuple[int, ...] = ()

    @property
    def pins(self) -> tuple[int, ...]:
        """Return the currently requested BCM lines."""

        return self._pins

    def configure(self, pins: tuple[int, ...]) -> None:
        """Request the given BCM lines as outputs through the bridge."""

        requested = tuple(sorted({int(pin) for pin in pins}))
        if not requested:
            raise BridgeError("At least one GPIO pin is required")
        if len(requested) > 64 or any(pin < 0 or pin > 31 for pin in requested):
            raise BridgeError("Invalid GPIO pin list")
        if requested == self._pins:
            return
        try:
            result = self._client.post(
                "/v1/gpio/configure",
                {"pins": list(requested), "active_low": self.active_low},
            )
            if result.get("ok") is not True:
                raise BridgeError("Bridge did not acknowledge the GPIO configuration")
        except BridgeError:
            self._pins = ()
            self._client.close()
            raise
        self._pins = requested

    def write(self, values: Mapping[int, bool]) -> None:
        """Set the requested lines to the given logical values."""

        if not self._pins:
            raise BridgeError("GPIO lines are not configured")
        payload = {str(pin): bool(values.get(pin, False)) for pin in self._pins}
        try:
            result = self._client.post("/v1/gpio/write", {"values": payload})
            if result.get("ok") is not True:
                raise BridgeError("Bridge did not acknowledge the GPIO write")
        except BridgeError:
            self._pins = ()
            self._client.close()
            raise

    def close(self) -> None:
        """Release the line handle in the add-on."""

        self._pins = ()
        try:
            self._client.post("/v1/gpio/close", {})
        except BridgeError:
            pass
        self._client.close()
