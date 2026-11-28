"""Test bootstrap that avoids importing the Home Assistant integration package."""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PACKAGE = "custom_components.nfc_reader_i2c"
if PACKAGE not in sys.modules:
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(ROOT / "custom_components" / "nfc_reader_i2c")]
    package.__package__ = PACKAGE
    sys.modules[PACKAGE] = package
