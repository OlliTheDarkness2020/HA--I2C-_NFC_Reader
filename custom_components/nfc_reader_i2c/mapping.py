"""Tag-to-action mapping lookup and execution."""

from __future__ import annotations

from typing import Any

from .const import (
    CONF_ACTIONS,
    CONF_ENABLED,
    CONF_NDEF_FILTER,
    DOMAIN,
    SUBTYPE_MAPPING,
)
from .ndef import NdefData
from .tag import TagScan, format_uid, normalize_uid


def _mapping_uid(subentry: Any) -> str | None:
    """Return the normalized UID of a mapping subentry."""

    raw = getattr(subentry, "unique_id", None) or subentry.data.get("tag_id", "")
    try:
        return normalize_uid(str(raw))
    except ValueError:
        return None


def mapping_matches(subentry: Any, uid: str, ndef: NdefData | None) -> bool:
    """Return whether a mapping applies to the given tag data."""

    if _mapping_uid(subentry) != uid:
        return False
    if not subentry.data.get(CONF_ENABLED, True):
        return False

    filter_text = str(subentry.data.get(CONF_NDEF_FILTER, "") or "").strip()
    if not filter_text:
        return True

    haystack = " ".join(
        part for part in (ndef.text if ndef else None, ndef.uri if ndef else None) if part
    ).casefold()
    return filter_text.casefold() in haystack


def find_mapping(
    entry: Any,
    uid: str,
    ndef: NdefData | None,
) -> Any | None:
    """Find the enabled mapping for a UID and optional NDEF filter."""

    for subentry in entry.get_subentries_of_type(SUBTYPE_MAPPING):
        if mapping_matches(subentry, uid, ndef):
            return subentry
    return None


def build_action_variables(scan: TagScan, mapping: Any | None) -> dict[str, Any]:
    """Build variables passed to a mapping action."""

    ndef = scan.ndef
    return {
        "tag_id": format_uid(scan.uid),
        "uid": scan.uid,
        "tag_type": scan.tag_type,
        "atqa": f"0x{scan.atqa:04X}",
        "sak": f"0x{scan.sak:02X}",
        "timestamp": scan.timestamp.isoformat(),
        "ndef_text": ndef.text if ndef else None,
        "ndef_uri": ndef.uri if ndef else None,
        "ndef_records": [record.as_dict() for record in ndef.records] if ndef else [],
        "ndef_size": ndef.size if ndef else 0,
        "ndef_error": ndef.error if ndef else None,
        "mapped": mapping is not None,
        "mapping": getattr(mapping, "title", None),
    }


async def async_run_mapping(
    hass: Any,
    subentry: Any,
    variables: dict[str, Any],
) -> None:
    """Execute the action sequence of a mapping subentry."""

    actions = subentry.data.get(CONF_ACTIONS) or []
    if not isinstance(actions, list) or not actions:
        return

    from homeassistant.core import Context
    from homeassistant.helpers.script import Script
    from homeassistant.helpers.script_variables import ScriptRunVariables

    context = Context()
    script = Script(
        hass,
        actions,
        f"{DOMAIN} mapping {subentry.unique_id}",
        DOMAIN,
        top_level=False,
    )
    # Non-top-level scripts expect an already scoped run-variable container.
    run_variables = ScriptRunVariables.create_top_level(variables)
    run_variables["context"] = context
    await script.async_run(run_variables=run_variables, context=context)
