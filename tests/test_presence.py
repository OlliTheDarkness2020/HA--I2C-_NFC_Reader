"""Tests for the presence/debounce tracker."""

from __future__ import annotations

from custom_components.nfc_reader_i2c.presence import PresenceTracker


def test_presence_triggers_once_until_removed() -> None:
    tracker = PresenceTracker(debounce_seconds=2.0)

    assert tracker.update("A", 0.0)
    assert not tracker.update("A", 0.1)
    assert not tracker.update("A", 10.0)

    assert not tracker.update(None, 10.1)
    assert tracker.update("A", 10.2)


def test_same_tag_is_debounced_after_removal() -> None:
    tracker = PresenceTracker(debounce_seconds=2.0)

    assert tracker.update("A", 0.0)
    tracker.update(None, 1.0)
    assert not tracker.update("A", 1.5)

    tracker.update(None, 2.1)
    assert tracker.update("A", 2.1)


def test_different_tag_triggers_even_without_absence() -> None:
    tracker = PresenceTracker(debounce_seconds=2.0)

    assert tracker.update("A", 0.0)
    assert tracker.update("B", 0.1)
    assert not tracker.update("B", 0.2)


def test_zero_debounce_triggers_after_reappearing() -> None:
    tracker = PresenceTracker(debounce_seconds=0.0)

    assert tracker.update("A", 0.0)
    tracker.update(None, 0.0)
    assert tracker.update("A", 0.0)


def test_reset_forgets_present_tag() -> None:
    tracker = PresenceTracker(debounce_seconds=0.0)
    tracker.update("A", 1.0)
    tracker.reset()
    assert tracker.present_uid is None
