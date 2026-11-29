"""Presence and debounce tracking for detected tags."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class PresenceTracker:
    """Track which tag is currently present and when it last triggered."""

    debounce_seconds: float = 2.0
    present_uid: str | None = None
    last_trigger_uid: str | None = None
    last_trigger_at: float = 0.0

    def update(self, uid: str | None, now: float) -> bool:
        """Update presence and return True when a new trigger should fire."""

        if uid is None:
            self.present_uid = None
            return False

        if self.present_uid == uid:
            return False

        self.present_uid = uid

        if (
            self.last_trigger_uid == uid
            and self.debounce_seconds > 0
            and now - self.last_trigger_at < self.debounce_seconds
        ):
            return False

        self.last_trigger_uid = uid
        self.last_trigger_at = now
        return True

    def mark_present(self, uid: str, now: float) -> None:
        """Mark a tag as present without triggering a scan event."""

        self.present_uid = uid
        self.last_trigger_uid = uid
        self.last_trigger_at = now

    def reset(self) -> None:
        """Forget the currently present tag."""

        self.present_uid = None
