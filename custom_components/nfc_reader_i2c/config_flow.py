"""Config, options and mapping subentry flows."""

from __future__ import annotations

from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from homeassistant.helpers.selector import (
    ActionSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_ACTIONS,
    CONF_ACTIVE_LOW,
    CONF_ADDRESS,
    CONF_BEEP_DURATION,
    CONF_BEEP_PAUSE,
    CONF_BRIDGE_URL,
    CONF_BUS,
    CONF_BUZZER_PIN,
    CONF_CONNECTION,
    CONF_DEBOUNCE,
    CONF_DEBUG,
    CONF_ENABLED,
    CONF_ERROR_BEEPS,
    CONF_FEEDBACK_CONTROLLER,
    CONF_FEEDBACK_ENABLED,
    CONF_FEEDBACK_SCRIPT_ERROR,
    CONF_FEEDBACK_SCRIPT_SUCCESS,
    CONF_FEEDBACK_SCRIPT_UNKNOWN,
    CONF_FEEDBACK_TYPE,
    CONF_LED_PIN,
    CONF_LED2_PIN,
    CONF_LED2_ROLE,
    CONF_LED3_PIN,
    CONF_LED3_ROLE,
    CONF_NDEF_FILTER,
    CONF_PI_GPIOCHIP,
    CONF_READ_NDEF,
    CONF_SUCCESS_BEEPS,
    CONF_TAG_ID,
    CONF_UNKNOWN_BEEPS,
    CONNECTION_BRIDGE,
    CONNECTION_DIRECT,
    CONTROLLER_PN532,
    CONTROLLER_RASPBERRY_PI,
    DEFAULT_ADDRESS,
    DEFAULT_BRIDGE_PORT,
    DEFAULT_BUS,
    DEFAULT_FEEDBACK_CONTROLLER,
    DEFAULT_FEEDBACK_TYPE,
    DEFAULT_PI_GPIOCHIP,
    DEFAULT_TITLE,
    DOMAIN,
    FEEDBACK_TYPE_BUZZER,
    FEEDBACK_TYPE_LED,
    FEEDBACK_TYPE_SCRIPT,
    PATTERN_ERROR,
    PATTERN_SUCCESS,
    PATTERN_UNKNOWN,
    PI_PIN_OPTIONS,
    PIN_NONE,
    PIN_P32,
    PIN_P34,
    ROLE_FAULT,
    ROLE_NONE,
    ReaderOptions,
    SUBTYPE_MAPPING,
)
from .bridge import (
    BridgeError,
    BridgeTransport,
    bridge_unique_id,
    normalize_bridge_url,
)
from .feedback import validate_feedback_config, validate_feedback_scripts
from .pn532 import Pn532Error, Pn532I2C
from .tag import InvalidUidError, format_uid, normalize_uid
from .transport import SmbusTransport

BUS_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=0, max=10, step=1, mode=NumberSelectorMode.BOX)
)
ADDRESS_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=8, max=119, step=1, mode=NumberSelectorMode.BOX)
)
DEBOUNCE_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=0,
        max=30,
        step=0.5,
        mode=NumberSelectorMode.BOX,
        unit_of_measurement="s",
    )
)
COUNT_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=0, max=5, step=1, mode=NumberSelectorMode.BOX)
)
DURATION_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=20,
        max=1000,
        step=10,
        mode=NumberSelectorMode.BOX,
        unit_of_measurement="ms",
    )
)
PIN_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(value=PIN_NONE, label="–"),
            SelectOptionDict(value=PIN_P32, label="P32 (PN532)"),
            SelectOptionDict(value=PIN_P34, label="P34 (PN532)"),
            *[
                SelectOptionDict(value=pin, label=f"{pin} (Raspberry Pi)")
                for pin in PI_PIN_OPTIONS
            ],
        ]
    )
)

LED_ROLE_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(value=PATTERN_SUCCESS, label="OK (mapping ran)"),
            SelectOptionDict(value=PATTERN_UNKNOWN, label="Unknown tag"),
            SelectOptionDict(value=PATTERN_ERROR, label="Error (action failed)"),
            SelectOptionDict(value=ROLE_FAULT, label="Fault (reader offline)"),
        ]
    )
)

FEEDBACK_CONTROLLER_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(
                value=CONTROLLER_PN532,
                label="PN532 (P32/P34)",
            ),
            SelectOptionDict(
                value=CONTROLLER_RASPBERRY_PI,
                label="Raspberry Pi (BCM)",
            ),
        ]
    )
)

FEEDBACK_TYPE_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(
                value=FEEDBACK_TYPE_BUZZER,
                label="Buzzer and LED (GPIO)",
            ),
            SelectOptionDict(
                value=FEEDBACK_TYPE_LED,
                label="LED only (GPIO)",
            ),
            SelectOptionDict(
                value=FEEDBACK_TYPE_SCRIPT,
                label="Script",
            ),
        ]
    )
)

PI_GPIOCHIP_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=0, max=7, step=1, mode=NumberSelectorMode.BOX)
)

CONNECTION_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(
                value=CONNECTION_DIRECT,
                label="Direct I2C",
            ),
            SelectOptionDict(
                value=CONNECTION_BRIDGE,
                label="HAOS app bridge",
            ),
        ]
    )
)

CONNECTION_SCHEMA = probatio.Schema(
    {
        probatio.Required(
            CONF_CONNECTION,
            default=CONNECTION_DIRECT,
        ): CONNECTION_SELECTOR,
    }
)

DIRECT_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_BUS, default=DEFAULT_BUS): BUS_SELECTOR,
        probatio.Required(CONF_ADDRESS, default=DEFAULT_ADDRESS): ADDRESS_SELECTOR,
    }
)

BRIDGE_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_BRIDGE_URL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.URL)
        ),
    }
)

OPTIONS_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_DEBUG, default=False): bool,
        probatio.Required(CONF_READ_NDEF, default=True): bool,
        probatio.Required(CONF_DEBOUNCE, default=2.0): DEBOUNCE_SELECTOR,
        probatio.Required(CONF_FEEDBACK_ENABLED, default=False): bool,
        probatio.Required(
            CONF_FEEDBACK_CONTROLLER,
            default=DEFAULT_FEEDBACK_CONTROLLER,
        ): FEEDBACK_CONTROLLER_SELECTOR,
        probatio.Required(
            CONF_FEEDBACK_TYPE,
            default=DEFAULT_FEEDBACK_TYPE,
        ): FEEDBACK_TYPE_SELECTOR,
        probatio.Required(
            CONF_PI_GPIOCHIP,
            default=DEFAULT_PI_GPIOCHIP,
        ): PI_GPIOCHIP_SELECTOR,
        probatio.Required(CONF_BUZZER_PIN, default=PIN_NONE): PIN_SELECTOR,
        probatio.Required(CONF_LED_PIN, default=PIN_NONE): PIN_SELECTOR,
        probatio.Required(CONF_LED2_PIN, default=PIN_NONE): PIN_SELECTOR,
        probatio.Required(CONF_LED3_PIN, default=PIN_NONE): PIN_SELECTOR,
        probatio.Required(CONF_ACTIVE_LOW, default=False): bool,
        probatio.Required(CONF_SUCCESS_BEEPS, default=1): COUNT_SELECTOR,
        probatio.Required(CONF_UNKNOWN_BEEPS, default=2): COUNT_SELECTOR,
        probatio.Required(CONF_ERROR_BEEPS, default=3): COUNT_SELECTOR,
        probatio.Required(CONF_BEEP_DURATION, default=80): DURATION_SELECTOR,
        probatio.Required(CONF_BEEP_PAUSE, default=80): DURATION_SELECTOR,
    }
)


def probe_pn532(bus: int, address: int) -> tuple[int, int, int, int]:
    """Open the bus and read the firmware version."""

    transport = SmbusTransport(bus, address)
    try:
        transport.open()
        return Pn532I2C(transport).get_firmware_version()
    finally:
        transport.close()


def probe_bridge(url: str) -> tuple[int, int, int, int]:
    """Open the bridge and read the PN532 firmware version."""

    transport = BridgeTransport(url)
    try:
        transport.open()
        return Pn532I2C(transport).get_firmware_version()
    finally:
        transport.close()


def _probe_error(err: Exception) -> str:
    """Translate a connection error into a form error key."""

    if isinstance(err, BridgeError):
        return "bridge_cannot_connect"
    if isinstance(err, FileNotFoundError):
        return "bus_not_found"
    if isinstance(err, PermissionError):
        return "permission_denied"
    return "cannot_connect"


class NfcReaderI2cConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up one PN532 reader."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Choose between direct I2C and the HAOS bridge app."""

        if user_input is not None:
            connection = str(
                user_input.get(CONF_CONNECTION, CONNECTION_DIRECT)
            )
            if connection == CONNECTION_BRIDGE:
                return await self.async_step_bridge()
            return await self.async_step_direct()

        return self.async_show_form(
            step_id="user",
            data_schema=CONNECTION_SCHEMA,
        )

    async def async_step_direct(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Set up a direct I2C connection."""

        errors: dict[str, str] = {}

        if user_input is not None:
            bus = int(user_input[CONF_BUS])
            address = int(user_input[CONF_ADDRESS])
            await self.async_set_unique_id(f"pn532_{bus}_{address}")
            self._abort_if_unique_id_configured()

            try:
                await self.hass.async_add_executor_job(
                    probe_pn532,
                    bus,
                    address,
                )
            except (OSError, Pn532Error) as err:
                errors["base"] = _probe_error(err)
            else:
                return self.async_create_entry(
                    title=DEFAULT_TITLE,
                    data={
                        CONF_CONNECTION: CONNECTION_DIRECT,
                        CONF_BUS: bus,
                        CONF_ADDRESS: address,
                    },
                )

        return self.async_show_form(
            step_id="direct",
            data_schema=DIRECT_SCHEMA,
            errors=errors,
        )

    async def async_step_bridge(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Set up the HAOS bridge app by URL."""

        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                url = normalize_bridge_url(str(user_input[CONF_BRIDGE_URL]))
            except ValueError:
                errors["base"] = "invalid_bridge_url"
            else:
                await self.async_set_unique_id(bridge_unique_id(url))
                self._abort_if_unique_id_configured()
                try:
                    await self.hass.async_add_executor_job(probe_bridge, url)
                except (OSError, Pn532Error) as err:
                    errors["base"] = _probe_error(err)
                except ValueError:
                    errors["base"] = "invalid_bridge_url"
                else:
                    return self.async_create_entry(
                        title=DEFAULT_TITLE,
                        data={
                            CONF_CONNECTION: CONNECTION_BRIDGE,
                            CONF_BRIDGE_URL: url,
                        },
                    )

        return self.async_show_form(
            step_id="bridge",
            data_schema=BRIDGE_SCHEMA,
            errors=errors,
        )

    async def async_step_hassio(
        self,
        discovery_info: HassioServiceInfo,
    ) -> ConfigFlowResult:
        """Handle discovery from the bridge app."""

        try:
            host = str(discovery_info.config["host"]).strip()
            port = int(discovery_info.config.get("port", DEFAULT_BRIDGE_PORT))
            url = normalize_bridge_url(f"http://{host}:{port}")
        except (KeyError, TypeError, ValueError):
            return self.async_abort(reason="invalid_discovery")

        self._discovered_url = url
        await self.async_set_unique_id(bridge_unique_id(url))
        self._abort_if_unique_id_configured()
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Confirm a discovered bridge before creating the entry."""

        url = getattr(self, "_discovered_url", None)
        if url is None:
            return self.async_abort(reason="invalid_discovery")

        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                await self.hass.async_add_executor_job(probe_bridge, url)
            except (OSError, Pn532Error) as err:
                errors["base"] = _probe_error(err)
            except ValueError:
                errors["base"] = "invalid_bridge_url"
            else:
                return self.async_create_entry(
                    title=DEFAULT_TITLE,
                    data={
                        CONF_CONNECTION: CONNECTION_BRIDGE,
                        CONF_BRIDGE_URL: url,
                    },
                )

        return self.async_show_form(
            step_id="hassio_confirm",
            description_placeholders={"url": url},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(_config_entry: ConfigEntry) -> NfcReaderI2cOptionsFlow:
        """Return the options flow."""

        return NfcReaderI2cOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls,
        config_entry: ConfigEntry,
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the supported mapping subentry type."""

        return {SUBTYPE_MAPPING: MappingSubentryFlow}


class NfcReaderI2cOptionsFlow(OptionsFlow):
    """Live-editable options."""

    def __init__(self) -> None:
        self._pending: dict[str, Any] = {}

    def _led_role_fields(self) -> dict[Any, Any]:
        """Return role selectors only for extra LEDs with a configured pin."""

        options = ReaderOptions.from_mapping(self.config_entry.options)
        stored_roles = {
            CONF_LED2_ROLE: options.led2_role,
            CONF_LED3_ROLE: options.led3_role,
        }
        fields: dict[Any, Any] = {}
        for pin_key, role_key in (
            (CONF_LED2_PIN, CONF_LED2_ROLE),
            (CONF_LED3_PIN, CONF_LED3_ROLE),
        ):
            if str(self._pending.get(pin_key, PIN_NONE)) == PIN_NONE:
                continue
            default_role = stored_roles[role_key]
            if default_role == ROLE_NONE:
                default_role = PATTERN_SUCCESS
            fields[
                probatio.Required(role_key, default=default_role)
            ] = LED_ROLE_SELECTOR
        return fields

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the options form."""

        if user_input is not None:
            if (
                error := validate_feedback_config(
                    user_input,
                    require_roles=False,
                )
            ) is not None:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self.add_suggested_values_to_schema(
                        OPTIONS_SCHEMA,
                        user_input,
                    ),
                    errors={"base": error},
                )
            # Keep option keys that are not part of this form (for example the
            # script feedback settings when the type is switched temporarily).
            self._pending = {**self.config_entry.options, **user_input}
            if self._led_role_fields():
                return await self.async_step_led_roles()
            return await self._async_finish()

        options = ReaderOptions.from_mapping(self.config_entry.options)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA,
                options.as_mapping(),
            ),
        )

    async def async_step_led_roles(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Ask for the meaning of each configured extra LED."""

        fields = self._led_role_fields()
        if not fields:
            return await self._async_finish()

        if user_input is not None:
            data = {**self._pending, **user_input}
            if (error := validate_feedback_config(data)) is not None:
                return self.async_show_form(
                    step_id="led_roles",
                    data_schema=self.add_suggested_values_to_schema(
                        probatio.Schema(fields),
                        data,
                    ),
                    errors={"base": error},
                )
            self._pending = data
            return await self._async_finish()

        return self.async_show_form(
            step_id="led_roles",
            data_schema=probatio.Schema(fields),
        )

    def _script_schema(self) -> probatio.Schema:
        """Return the script form with the currently available scripts."""

        options = [
            SelectOptionDict(value=state.entity_id, label=state.name)
            for state in self.hass.states.async_all("script")
        ]
        selector = SelectSelector(
            SelectSelectorConfig(options=options, custom_value=True)
        )
        return probatio.Schema(
            {
                probatio.Optional(CONF_FEEDBACK_SCRIPT_SUCCESS): selector,
                probatio.Optional(CONF_FEEDBACK_SCRIPT_UNKNOWN): selector,
                probatio.Optional(CONF_FEEDBACK_SCRIPT_ERROR): selector,
            }
        )

    async def async_step_feedback_scripts(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Ask which script signals each feedback pattern."""

        if user_input is not None:
            data = {**self._pending, **user_input}
            if (
                error := validate_feedback_config(data)
                or validate_feedback_scripts(data)
            ) is not None:
                return self.async_show_form(
                    step_id="feedback_scripts",
                    data_schema=self.add_suggested_values_to_schema(
                        self._script_schema(),
                        data,
                    ),
                    errors={"base": error},
                )
            self._pending = data
            return self.async_create_entry(data=data)

        return self.async_show_form(
            step_id="feedback_scripts",
            data_schema=self.add_suggested_values_to_schema(
                self._script_schema(),
                ReaderOptions.from_mapping(self._pending).as_mapping(),
            ),
        )

    def _feedback_scripts_needed(self) -> bool:
        """Return whether the script feedback form is required."""

        options = ReaderOptions.from_mapping(self._pending)
        return (
            options.feedback_enabled
            and options.feedback_type == FEEDBACK_TYPE_SCRIPT
        )

    async def _async_finish(self) -> ConfigFlowResult:
        """Show the script form when needed, otherwise save the options."""

        if self._feedback_scripts_needed():
            return await self.async_step_feedback_scripts()
        return self.async_create_entry(data=dict(self._pending))


class MappingSubentryFlow(ConfigSubentryFlow):
    """Add or edit a tag-to-action mapping."""

    def _schema(
        self,
        manager: Any | None,
        *,
        include_tag: bool,
    ) -> probatio.Schema:
        """Build the mapping form schema."""

        fields: dict[Any, Any] = {}

        if include_tag:
            recent = manager.recent_uids if manager is not None else []
            if recent:
                fields[probatio.Required(CONF_TAG_ID)] = SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=uid, label=format_uid(uid))
                            for uid in recent
                        ],
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            else:
                fields[probatio.Required(CONF_TAG_ID)] = TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEXT)
                )

        fields[probatio.Required(CONF_ACTIONS)] = ActionSelector()
        fields[probatio.Optional(CONF_NDEF_FILTER, default="")] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        )
        fields[probatio.Required(CONF_ENABLED, default=True)] = bool
        return probatio.Schema(fields)

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> SubentryFlowResult:
        """Add a mapping."""

        entry = self._get_entry()
        manager = getattr(getattr(entry, "runtime_data", None), "manager", None)
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                uid = normalize_uid(str(user_input.get(CONF_TAG_ID, "")))
            except (InvalidUidError, ValueError):
                errors["base"] = "invalid_tag_id"
            else:
                actions = user_input.get(CONF_ACTIONS) or []
                if not isinstance(actions, list) or not actions:
                    errors["base"] = "no_actions"
                elif any(
                    subentry.unique_id == uid
                    for subentry in entry.get_subentries_of_type(SUBTYPE_MAPPING)
                ):
                    errors["base"] = "already_configured"
                else:
                    return self.async_create_entry(
                        title=format_uid(uid),
                        data={
                            CONF_TAG_ID: uid,
                            CONF_ACTIONS: actions,
                            CONF_NDEF_FILTER: str(
                                user_input.get(CONF_NDEF_FILTER, "") or ""
                            ).strip(),
                            CONF_ENABLED: bool(user_input.get(CONF_ENABLED, True)),
                        },
                        unique_id=uid,
                    )

        suggested: dict[str, Any] = {}
        if manager is not None and manager.recent_uids:
            suggested[CONF_TAG_ID] = manager.recent_uids[0]

        schema = self._schema(manager, include_tag=True)
        if suggested:
            schema = self.add_suggested_values_to_schema(schema, suggested)

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> SubentryFlowResult:
        """Edit an existing mapping; the tag UID is intentionally immutable."""

        entry = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        manager = getattr(getattr(entry, "runtime_data", None), "manager", None)
        errors: dict[str, str] = {}

        if user_input is not None:
            actions = user_input.get(CONF_ACTIONS) or []
            if not isinstance(actions, list) or not actions:
                errors["base"] = "no_actions"
            else:
                return self.async_update_and_abort(
                    entry,
                    subentry,
                    data_updates={
                        CONF_ACTIONS: actions,
                        CONF_NDEF_FILTER: str(
                            user_input.get(CONF_NDEF_FILTER, "") or ""
                        ).strip(),
                        CONF_ENABLED: bool(user_input.get(CONF_ENABLED, True)),
                    },
                )

        schema = self._schema(manager, include_tag=False)
        schema = self.add_suggested_values_to_schema(
            schema,
            {
                CONF_ACTIONS: subentry.data.get(CONF_ACTIONS, []),
                CONF_NDEF_FILTER: subentry.data.get(CONF_NDEF_FILTER, ""),
                CONF_ENABLED: subentry.data.get(CONF_ENABLED, True),
            },
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=schema,
            errors=errors,
        )
