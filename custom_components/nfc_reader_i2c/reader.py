"""Runtime manager for the PN532 reader."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .bridge import BridgeGpioOutput, BridgeTransport
from .const import (
    CONF_BRIDGE_URL,
    CONF_CONNECTION,
    CONNECTION_BRIDGE,
    DOMAIN,
    EVENT_TAG_SCANNED,
    EVENT_UNKNOWN_TAG,
    MAX_NDEF_BYTES,
    NDEF_READ_TIMEOUT,
    PATTERN_ERROR,
    PATTERN_SUCCESS,
    PATTERN_UNKNOWN,
    SCAN_INTERVAL,
    ReaderOptions,
)
from .feedback import (
    build_feedback_sequence,
    fault_pins,
    pi_output_values,
    pn532_output_value,
)
from .gpio import GpioError, LinuxGpioOutput
from .mapping import async_run_mapping, build_action_variables, find_mapping
from .ndef import NdefData, NdefError, parse_type2_memory
from .ndef_write import NdefWriteError, WritePlan, plan_write
from .pn532 import (
    PassiveTarget,
    Pn532Error,
    Pn532I2C,
)
from .presence import PresenceTracker
from .tag import InvalidUidError, TagScan, classify_tag, is_type2, normalize_uid
from .transport import SmbusTransport

_LOGGER = logging.getLogger(__name__)

FAILURE_THRESHOLD = 3
MAX_BACKOFF = 30.0
WRITE_PAGE_DELAY = 0.01


class NfcReaderManager:
    """Own the PN532 connection, polling loop and scan dispatch."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the manager."""

        self.hass = hass
        self.entry = entry
        self.options = ReaderOptions.from_mapping(entry.options)

        bridge_url = entry.data.get(CONF_BRIDGE_URL)
        self._bridge_url: str | None = None
        if entry.data.get(CONF_CONNECTION) == CONNECTION_BRIDGE and bridge_url:
            self._bridge_url = str(bridge_url)
            self.transport: SmbusTransport | BridgeTransport = BridgeTransport(
                self._bridge_url
            )
        else:
            self.transport = SmbusTransport(
                entry.data["bus"],
                entry.data["address"],
            )
        self.pn532 = Pn532I2C(self.transport)
        self._presence = PresenceTracker(self.options.debounce_seconds)

        self._lock = asyncio.Lock()
        self._write_lock = asyncio.Lock()
        self._writing = False
        self._feedback_lock = asyncio.Lock()
        self._pi_gpio: LinuxGpioOutput | BridgeGpioOutput | None = None
        self._pi_gpio_key: tuple[Any, ...] | None = None
        self._fault_active = False
        self._task: asyncio.Task[None] | None = None
        self._action_tasks: set[asyncio.Task[None]] = set()
        self._listeners: list[Callable[[], None]] = []
        self._event_callback: Callable[[str, dict[str, Any]], None] | None = None

        self._connected = False
        self._failures = 0
        self._stopping = False
        self._firmware: tuple[int, int, int, int] | None = None

        self._last_scan: TagScan | None = None
        self._last_mapping: str | None = None
        self._recent: deque[TagScan] = deque(maxlen=10)

    @property
    def connected(self) -> bool:
        """Return whether the reader is currently reachable."""

        return self._connected

    @property
    def last_scan(self) -> TagScan | None:
        """Return the most recent scan."""

        return self._last_scan

    @property
    def last_mapping(self) -> str | None:
        """Return the mapping title used for the most recent scan."""

        return self._last_mapping

    @property
    def firmware_version(self) -> str | None:
        """Return a short firmware version string."""

        if self._firmware is None:
            return None
        return f"{self._firmware[1]}.{self._firmware[2]}"

    @property
    def recent_uids(self) -> list[str]:
        """Return recently seen UIDs, newest first, without duplicates."""

        result: list[str] = []
        for scan in self._recent:
            if scan.uid not in result:
                result.append(scan.uid)
        return result

    async def async_initialize(self) -> tuple[int, int, int, int]:
        """Open the bus, read firmware and configure the PN532."""

        try:
            firmware = await self._async_open()
        except Exception:
            await self._async_close()
            raise
        self._firmware = firmware
        self._connected = True
        return firmware

    async def async_start(self) -> None:
        """Start the background polling task."""

        if self._task is not None:
            return
        self._stopping = False
        self._task = self.hass.async_create_background_task(
            self._run(),
            f"{DOMAIN}_scan",
            eager_start=True,
        )

    async def async_stop(self) -> None:
        """Stop polling and close the bus."""

        self._stopping = True

        task = self._task
        self._task = None
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

        for action_task in list(self._action_tasks):
            action_task.cancel()
        for action_task in list(self._action_tasks):
            with suppress(asyncio.CancelledError):
                await action_task
        self._action_tasks.clear()

        await self._async_close()
        await self._async_close_pi_gpio()
        self._fault_active = False

    @callback
    def async_apply_options(self, options: Mapping[str, Any]) -> None:
        """Apply changed options without reloading the entry."""

        previous = self.options
        self.options = ReaderOptions.from_mapping(options)
        self._presence.debounce_seconds = self.options.debounce_seconds
        self._notify()
        if self._pi_gpio is not None and (
            not self.options.feedback_enabled
            or self._pi_feedback_changed(previous, self.options)
        ):
            self.hass.async_create_task(
                self._async_refresh_pi_gpio(),
                name=f"{DOMAIN}_refresh_pi_gpio",
                eager_start=True,
            )

    @callback
    def async_add_listener(
        self,
        update_callback: Callable[[], None],
    ) -> Callable[[], None]:
        """Register a state listener."""

        self._listeners.append(update_callback)

        @callback
        def remove_listener() -> None:
            if update_callback in self._listeners:
                self._listeners.remove(update_callback)

        return remove_listener

    @callback
    def set_event_callback(
        self,
        event_callback: Callable[[str, dict[str, Any]], None] | None,
    ) -> None:
        """Register the event entity callback."""

        self._event_callback = event_callback

    async def async_play_feedback(self, pattern: str) -> None:
        """Play a configured buzzer/LED pattern."""

        options = self.options
        sequence = build_feedback_sequence(pattern, options)
        if not sequence:
            return

        use_pn532 = options.feedback_controller == CONTROLLER_PN532
        async with self._feedback_lock:
            for step in sequence:
                if use_pn532:
                    await self._async_write_pn532_gpio(
                        pn532_output_value(step.active, options)
                    )
                values = pi_output_values(
                    step.active,
                    pattern,
                    options,
                    self._fault_active,
                )
                if values:
                    await self._async_write_pi_gpio(values)
                if step.delay > 0:
                    await asyncio.sleep(step.delay)

    async def _run(self) -> None:
        """Poll the reader until cancelled."""

        while not self._stopping:
            try:
                scan = await self._async_poll()
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - keep the loop alive
                await self._async_handle_failure(err)
                await asyncio.sleep(self._backoff())
                continue

            if self._failures:
                self._failures = 0
                self._connected = True
                self._notify()
                await self._async_apply_fault_indicator(False)

            if scan is not None:
                try:
                    await self._async_handle_scan(scan)
                except asyncio.CancelledError:
                    raise
                except Exception:  # noqa: BLE001 - a scan must not kill polling
                    _LOGGER.exception("Error while handling an NFC scan")

            await asyncio.sleep(SCAN_INTERVAL)

    async def _async_poll(self) -> TagScan | None:
        """Poll once and return a scan if a new tag triggered."""

        if self._writing:
            return None

        async with self._lock:
            if not self.transport.is_open:
                await self.hass.async_add_executor_job(self.transport.open)
                await self.hass.async_add_executor_job(self.pn532.sam_configuration)
                await self.hass.async_add_executor_job(
                    self.pn532.set_passive_activation_retries
                )
            target = await self.hass.async_add_executor_job(self.pn532.read_passive_target)

        now = time.monotonic()
        if target is None:
            self._presence.update(None, now)
            return None

        if not self._presence.update(target.uid_hex, now):
            return None

        scan = TagScan(
            uid=target.uid_hex,
            uid_bytes=target.uid,
            atqa=target.atqa,
            sak=target.sak,
            tag_type=classify_tag(target.atqa, target.sak),
            timestamp=datetime.now(UTC),
        )
        ndef = await self._async_read_ndef(scan, target)
        if self._writing:
            return None
        return replace(scan, ndef=ndef)

    async def _async_read_ndef(
        self,
        scan: TagScan,
        target: PassiveTarget,
    ) -> NdefData | None:
        """Read and parse NDEF data when enabled and supported."""

        if not self.options.read_ndef:
            return None
        if not is_type2(target.atqa, target.sak):
            return NdefData(error="unsupported_tag_type")

        deadline = time.monotonic() + NDEF_READ_TIMEOUT
        try:
            memory = await self._async_read_type2_memory(deadline)
            return parse_type2_memory(memory)
        except NdefError as err:
            return NdefData(error=str(err))
        except (OSError, Pn532Error) as err:
            _LOGGER.debug("Could not read NDEF data from %s: %s", scan.uid, err)
            return NdefData(error="read_error")

    async def _async_read_type2_memory(self, deadline: float) -> bytes:
        """Read the capability container and NDEF data area of a Type 2 tag."""

        first = await self._async_read_page(3)
        if len(first) < 4:
            raise NdefError("cc_truncated")
        if first[0] != 0xE1:
            raise NdefError("invalid_cc")
        if first[1] & 0xF0 != 0x10:
            raise NdefError("unsupported_cc_version")
        if first[3] & 0xF0:
            raise NdefError("read_protected")

        capacity = min(first[2] * 8, MAX_NDEF_BYTES)
        if capacity <= 0:
            raise NdefError("no_ndef")

        memory = bytearray()
        page = 4
        while len(memory) < capacity:
            if time.monotonic() > deadline:
                raise NdefError("timeout")
            chunk = await self._async_read_page(page)
            if not chunk:
                raise NdefError("read_error")
            memory.extend(chunk)
            page += 4

        return bytes(first[:4]) + bytes(memory[:capacity])

    async def _async_read_page(self, page: int) -> bytes:
        """Read one 16-byte page block from the tag."""

        async with self._lock:
            if not self.transport.is_open:
                raise OSError("I2C bus is closed")
            return await self.hass.async_add_executor_job(
                self.pn532.read_mifare_page,
                page,
            )

    async def async_write_tag(
        self,
        *,
        tag_id: str,
        text: str | None = None,
        uri: str | None = None,
        language: str = "en",
        timeout: float = 20.0,
        dry_run: bool = False,
        force: bool = False,
    ) -> dict[str, Any]:
        """Write one text or URI NDEF message to a matching Type 2 tag."""

        try:
            normalized = normalize_uid(tag_id)
        except InvalidUidError as err:
            raise NdefWriteError("tag_id_invalid") from err
        if timeout <= 0:
            raise NdefWriteError("timeout_invalid", tag_id=normalized)
        if (text is None) == (uri is None):
            raise NdefWriteError("payload_ambiguous", tag_id=normalized)

        async with self._write_lock:
            self._writing = True
            try:
                async with self._lock:
                    await self._async_ensure_open_locked(normalized)
                    target = await self._async_wait_for_target_locked(
                        normalized,
                        timeout,
                    )
                    if not is_type2(target.atqa, target.sak):
                        raise NdefWriteError(
                            "unsupported_tag_type",
                            tag_id=target.uid_hex,
                        )

                    # Suppress a follow-up scan for the tag we are touching.
                    self._presence.mark_present(target.uid_hex, time.monotonic())

                    memory = await self._async_read_type2_memory_locked(
                        time.monotonic() + NDEF_READ_TIMEOUT,
                        target.uid_hex,
                    )
                    plan = plan_write(
                        memory,
                        tag_id=target.uid_hex,
                        text=text,
                        uri=uri,
                        language=language,
                        force=force,
                    )
                    result: dict[str, Any] = {
                        "tag_id": plan.tag_id,
                        "capacity": plan.capacity,
                        "bytes": len(plan.tlv),
                        "padded_bytes": plan.padded_size,
                        "pages": len(plan.pages),
                        "dry_run": dry_run,
                        "verified": False,
                    }
                    if dry_run:
                        return result

                    for index, (page, data) in enumerate(plan.pages):
                        if page < 4:
                            raise NdefWriteError(
                                "protected_page",
                                tag_id=plan.tag_id,
                                pages_written=index,
                            )
                        try:
                            await self.hass.async_add_executor_job(
                                self.pn532.write_mifare_page,
                                page,
                                data,
                            )
                        except (OSError, Pn532Error) as err:
                            raise NdefWriteError(
                                "write_failed",
                                tag_id=plan.tag_id,
                                pages_written=index,
                            ) from err
                        # NTAG/Ultralight need time to commit each EEPROM page.
                        await asyncio.sleep(WRITE_PAGE_DELAY)

                    await self._async_verify_write_locked(plan)
                    result["verified"] = True
                    return result
            finally:
                self._writing = False

    async def _async_ensure_open_locked(self, tag_id: str) -> None:
        """Open and initialize the reader while the caller holds the bus lock."""

        if self.transport.is_open:
            return
        try:
            await self.hass.async_add_executor_job(self.transport.open)
            await self.hass.async_add_executor_job(self.pn532.sam_configuration)
            await self.hass.async_add_executor_job(
                self.pn532.set_passive_activation_retries
            )
        except (OSError, Pn532Error) as err:
            raise NdefWriteError("reader_unavailable", tag_id=tag_id) from err

    async def _async_wait_for_target_locked(
        self,
        tag_id: str,
        timeout: float,
    ) -> PassiveTarget:
        """Wait for the requested tag while the caller holds the bus lock."""

        deadline = time.monotonic() + timeout
        seen_uid: str | None = None
        while True:
            try:
                target = await self.hass.async_add_executor_job(
                    self.pn532.read_passive_target
                )
            except (OSError, Pn532Error) as err:
                raise NdefWriteError("reader_unavailable", tag_id=tag_id) from err

            if target is not None:
                seen_uid = target.uid_hex
                if target.uid_hex == tag_id:
                    return target

            if time.monotonic() >= deadline:
                code = "wrong_tag" if seen_uid is not None else "tag_not_found"
                raise NdefWriteError(code, tag_id=tag_id)
            await asyncio.sleep(0.1)

    async def _async_read_type2_memory_locked(
        self,
        deadline: float,
        tag_id: str,
    ) -> bytes:
        """Read the CC and data area while the caller holds the bus lock."""

        try:
            first = await self._async_read_page_locked(3)
        except (OSError, Pn532Error) as err:
            raise NdefWriteError("read_error", tag_id=tag_id) from err
        if len(first) < 4:
            raise NdefWriteError("cc_truncated", tag_id=tag_id)

        capacity = min(first[2] * 8, MAX_NDEF_BYTES)
        memory = bytearray()
        page = 4
        try:
            while len(memory) < capacity:
                if time.monotonic() > deadline:
                    raise NdefWriteError("read_timeout", tag_id=tag_id)
                # Read aligned four-page blocks; starting at page 4 avoids
                # over-reading past the last addressable page on 2 KB tags.
                memory.extend(await self._async_read_page_locked(page))
                page += 4
        except (OSError, Pn532Error) as err:
            raise NdefWriteError("read_error", tag_id=tag_id) from err

        return bytes(first[:4]) + bytes(memory[:capacity])

    async def _async_read_page_locked(self, page: int) -> bytes:
        """Read one page block while the caller holds the bus lock."""

        if not self.transport.is_open:
            raise OSError("I2C bus is closed")
        return await self.hass.async_add_executor_job(
            self.pn532.read_mifare_page,
            page,
        )

    async def _async_verify_write_locked(self, plan: WritePlan) -> None:
        """Read the written TLV back and compare it byte for byte."""

        last_page = plan.pages[-1][0]
        readback = bytearray()
        try:
            page = 4
            while page <= last_page:
                readback.extend(await self._async_read_page_locked(page))
                page += 4
        except (OSError, Pn532Error) as err:
            raise NdefWriteError(
                "verification_failed",
                tag_id=plan.tag_id,
                pages_written=len(plan.pages),
            ) from err

        if bytes(readback[: len(plan.tlv)]) != plan.tlv:
            raise NdefWriteError(
                "verification_failed",
                tag_id=plan.tag_id,
                pages_written=len(plan.pages),
            )

    async def _async_handle_scan(self, scan: TagScan) -> None:
        """Dispatch a newly detected tag."""

        self._last_scan = scan
        self._last_mapping = None
        self._recent.appendleft(scan)

        if self.options.debug:
            self._notify()
            _LOGGER.info(
                "NFC debug: uid=%s type=%s atqa=0x%04X sak=0x%02X ndef_text=%r "
                "ndef_uri=%r ndef_error=%r",
                scan.uid,
                scan.tag_type,
                scan.atqa,
                scan.sak,
                scan.ndef.text if scan.ndef else None,
                scan.ndef.uri if scan.ndef else None,
                scan.ndef.error if scan.ndef else None,
            )
            if scan.ndef and scan.ndef.raw:
                _LOGGER.debug("NFC debug raw NDEF: %s", scan.ndef.raw.hex().upper())
            return

        mapping = find_mapping(self.entry, scan.uid, scan.ndef)
        self._last_mapping = mapping.title if mapping is not None else None
        self._notify()

        variables = build_action_variables(scan, mapping)
        event_data = dict(variables)
        event_data["mapped"] = mapping is not None

        if mapping is not None:
            self.hass.bus.async_fire(EVENT_TAG_SCANNED, event_data)
            if self._event_callback is not None:
                self._event_callback("scanned", event_data)

            task = self.hass.async_create_task(
                self._async_run_mapping(mapping, variables),
                name=f"{DOMAIN}_mapping_{scan.uid}",
                eager_start=True,
            )
            self._action_tasks.add(task)
            task.add_done_callback(self._action_tasks.discard)

            _LOGGER.info(
                "NFC tag %s scanned (mapping: %s)",
                scan.uid,
                self._last_mapping,
            )
            await self.async_play_feedback(PATTERN_SUCCESS)
            return

        self.hass.bus.async_fire(EVENT_UNKNOWN_TAG, event_data)
        if self._event_callback is not None:
            self._event_callback("unknown_tag", event_data)

        _LOGGER.info("NFC tag %s scanned (no mapping)", scan.uid)
        await self.async_play_feedback(PATTERN_UNKNOWN)

    async def _async_run_mapping(
        self,
        mapping: Any,
        variables: dict[str, Any],
    ) -> None:
        """Run a mapping and signal errors via feedback."""

        try:
            await async_run_mapping(self.hass, mapping, variables)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - user actions can fail in many ways
            _LOGGER.exception("NFC mapping %s failed", mapping.unique_id)
            await self.async_play_feedback(PATTERN_ERROR)

    async def _async_write_pn532_gpio(self, value: int) -> None:
        """Write a PN532 P3 value without failing the polling loop."""

        async with self._lock:
            if not self.transport.is_open:
                return
            try:
                await self.hass.async_add_executor_job(
                    self.pn532.write_gpio,
                    value,
                    0,
                    0,
                )
            except (OSError, Pn532Error) as err:
                _LOGGER.debug("Could not write PN532 GPIO: %s", err)

    async def _async_write_pi_gpio(self, values: Mapping[int, bool]) -> None:
        """Write the Raspberry Pi feedback lines without failing the scan."""

        options = self.options
        pins = tuple(sorted(values))
        if not pins:
            return

        def _write() -> None:
            config = (
                self._bridge_url,
                None if self._bridge_url is not None else options.pi_gpiochip,
                options.active_low,
                pins,
            )
            if self._pi_gpio is not None and self._pi_gpio_key != config:
                self._pi_gpio.close()
                self._pi_gpio = None
                self._pi_gpio_key = None
            if self._pi_gpio is None:
                if self._bridge_url is not None:
                    self._pi_gpio = BridgeGpioOutput(
                        self._bridge_url,
                        active_low=options.active_low,
                    )
                else:
                    self._pi_gpio = LinuxGpioOutput(
                        chip=options.pi_gpiochip,
                        active_low=options.active_low,
                    )
                self._pi_gpio_key = config
            self._pi_gpio.configure(pins)
            self._pi_gpio.write({pin: bool(values.get(pin, False)) for pin in pins})

        try:
            await self.hass.async_add_executor_job(_write)
        except (OSError, GpioError, ValueError) as err:
            _LOGGER.warning(
                "Could not write Raspberry Pi GPIO feedback: %s",
                err,
            )

    async def _async_close_pi_gpio(self) -> None:
        """Release Raspberry Pi GPIO lines and leave the outputs inactive."""

        async with self._feedback_lock:
            gpio, self._pi_gpio = self._pi_gpio, None
            self._pi_gpio_key = None
            if gpio is None:
                return
            try:
                if gpio.pins:
                    await self.hass.async_add_executor_job(
                        gpio.write,
                        {pin: False for pin in gpio.pins},
                    )
            except (OSError, GpioError, ValueError) as err:
                _LOGGER.debug("Could not reset Raspberry Pi GPIO outputs: %s", err)
            await self.hass.async_add_executor_job(gpio.close)

    async def _async_refresh_pi_gpio(self) -> None:
        """Reopen the Raspberry Pi lines after an option change."""

        self._fault_active = False
        await self._async_close_pi_gpio()
        if fault_pins(self.options):
            await self._async_apply_fault_indicator(not self._connected)

    async def _async_apply_fault_indicator(self, active: bool) -> None:
        """Drive the fault LED after a connection state change."""

        if active == self._fault_active:
            return
        self._fault_active = active
        options = self.options
        if not options.feedback_enabled or not fault_pins(options):
            return
        async with self._feedback_lock:
            values = pi_output_values(False, "", options, active)
            if values:
                await self._async_write_pi_gpio(values)

    @staticmethod
    def _pi_feedback_changed(
        previous: ReaderOptions,
        current: ReaderOptions,
    ) -> bool:
        """Return whether the Raspberry Pi feedback configuration changed."""

        return (
            previous.feedback_controller,
            previous.pi_gpiochip,
            previous.active_low,
            previous.buzzer_pin,
            previous.led_pin,
            previous.led2_pin,
            previous.led2_role,
            previous.led3_pin,
            previous.led3_role,
        ) != (
            current.feedback_controller,
            current.pi_gpiochip,
            current.active_low,
            current.buzzer_pin,
            current.led_pin,
            current.led2_pin,
            current.led2_role,
            current.led3_pin,
            current.led3_role,
        )

    async def _async_handle_failure(self, err: Exception) -> None:
        """Count a failure, mark the reader offline and reset the bus."""

        self._failures += 1
        # A failure can happen after the tag was marked as present, for
        # example while reading NDEF data. Forget that state so the next
        # successful poll can dispatch the tag again.
        self._presence.reset()
        if self._failures == 1 or self._failures % 20 == 0:
            _LOGGER.warning(
                "PN532 read failed (%s attempt(s)): %s",
                self._failures,
                err,
            )
        else:
            _LOGGER.debug("PN532 read failed: %s", err)

        if self._connected and self._failures >= FAILURE_THRESHOLD:
            self._connected = False
            self._notify()
            await self._async_apply_fault_indicator(True)

        await self._async_close()

    async def _async_open(self) -> tuple[int, int, int, int]:
        """Open and initialize the bus. The caller must hold no lock."""

        async with self._lock:
            if not self.transport.is_open:
                await self.hass.async_add_executor_job(self.transport.open)
            firmware = await self.hass.async_add_executor_job(
                self.pn532.get_firmware_version
            )
            await self.hass.async_add_executor_job(self.pn532.sam_configuration)
            await self.hass.async_add_executor_job(
                self.pn532.set_passive_activation_retries
            )
            return firmware

    async def _async_close(self) -> None:
        """Close the bus if open."""

        async with self._lock:
            await self.hass.async_add_executor_job(self.transport.close)

    def _backoff(self) -> float:
        """Return a capped exponential backoff delay."""

        return min(MAX_BACKOFF, 2.0 ** min(self._failures, 5))

    @callback
    def _notify(self) -> None:
        """Notify entity listeners."""

        for update_callback in list(self._listeners):
            try:
                update_callback()
            except Exception:  # noqa: BLE001 - one entity must not stop others
                _LOGGER.exception("Error while updating an NFC reader entity")