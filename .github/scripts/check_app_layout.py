#!/usr/bin/env python3
"""Validate repository layout, metadata and YAML syntax.

The checks mirror what Home Assistant, HACS and the app (add-on) store expect
from this repository. They only use the standard library, so the script runs
locally without installing anything; PyYAML is used for the YAML syntax check
when it is available (CI installs it).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "nfc_reader_i2c_bridge"
INTEGRATION_DIR = ROOT / "custom_components" / "nfc_reader_i2c"

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
HA_VERSION = re.compile(r"^\d{4}\.\d+(\.\d+)?$")
KNOWN_ARCHES = {"aarch64", "amd64", "armv7", "armhf", "i386"}

REQUIRED_APP_FILES = (
    "config.yaml",
    "Dockerfile",
    "build.yaml",
    "apparmor.txt",
    "icon.png",
    "README.md",
    "bridge.py",
    "gpio_backend.py",
)

REQUIRED_APP_KEYS = (
    "name",
    "version",
    "slug",
    "description",
    "arch",
    "startup",
    "boot",
    "options",
    "schema",
)

REQUIRED_MANIFEST_KEYS = (
    "domain",
    "name",
    "codeowners",
    "documentation",
    "issue_tracker",
    "iot_class",
    "version",
)

errors: list[str] = []


def fail(message: str) -> None:
    errors.append(message)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def top_level_block(text: str) -> dict[str, list[str]]:
    """Return top-level keys mapped to their raw indented child lines."""

    block: dict[str, list[str]] = {}
    current: str | None = None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[0].isspace():
            if current is not None:
                block[current].append(raw.strip())
            continue
        key, _, value = raw.partition(":")
        current = key.strip()
        block[current] = []
        if value.strip():
            block[current].append(value.strip())
    return block


def scalar(block: dict[str, list[str]], key: str) -> str | None:
    values = block.get(key, [])
    if not values:
        return None
    return values[0].strip().strip('"').strip("'")


def list_items(block: dict[str, list[str]], key: str) -> list[str]:
    items = []
    for line in block.get(key, []):
        if line.startswith("- "):
            items.append(line[2:].strip().strip('"').strip("'"))
    return items


def mapping_keys(block: dict[str, list[str]], key: str) -> list[str]:
    return [line.split(":", 1)[0].strip() for line in block.get(key, []) if ":" in line]


def check_app_layout() -> None:
    if not APP_DIR.is_dir():
        fail(f"app directory {APP_DIR.name} is missing")
        return
    for name in REQUIRED_APP_FILES:
        if not (APP_DIR / name).is_file():
            fail(f"app file {name} is missing")

    config_path = APP_DIR / "config.yaml"
    if not config_path.is_file():
        return
    config = top_level_block(read_text(config_path))
    for key in REQUIRED_APP_KEYS:
        if key not in config:
            fail(f"app config.yaml is missing the key {key!r}")

    version = scalar(config, "version")
    if version and not SEMVER.match(version):
        fail(f"app version {version!r} is not a semantic version")

    slug = scalar(config, "slug")
    if slug and slug != APP_DIR.name:
        fail(f"app slug {slug!r} does not match the folder name {APP_DIR.name!r}")

    arches = list_items(config, "arch")
    if not arches:
        fail("app config.yaml lists no architectures")
    unknown = sorted(set(arches) - KNOWN_ARCHES)
    if unknown:
        fail(f"app config.yaml lists unknown architectures: {', '.join(unknown)}")

    options = mapping_keys(config, "options")
    schema = mapping_keys(config, "schema")
    if options != schema:
        fail("app config.yaml options and schema keys differ: " f"{options} != {schema}")

    build_path = APP_DIR / "build.yaml"
    if build_path.is_file():
        build = top_level_block(read_text(build_path))
        build_arches = mapping_keys(build, "build_from")
        if sorted(build_arches) != sorted(arches):
            fail(
                "build.yaml build_from architectures differ from config.yaml arch: "
                f"{sorted(build_arches)} != {sorted(arches)}"
            )

    dockerfile_path = APP_DIR / "Dockerfile"
    if dockerfile_path.is_file():
        dockerfile = read_text(dockerfile_path)
        first = next((line for line in dockerfile.splitlines() if line.strip()), "")
        if not first.upper().startswith("FROM "):
            fail("Dockerfile does not start with a FROM instruction")
        if "CMD " not in dockerfile and "ENTRYPOINT " not in dockerfile:
            fail("Dockerfile defines neither CMD nor ENTRYPOINT")
        copied = " ".join(
            line for line in dockerfile.splitlines() if line.upper().startswith("COPY ")
        )
        for module in sorted(APP_DIR.glob("*.py")):
            if module.name not in copied:
                fail(f"Dockerfile does not COPY {module.name} into the image")

    for locale in ("en", "de"):
        if not (APP_DIR / "translations" / f"{locale}.yaml").is_file():
            fail(f"app translation {locale}.yaml is missing")


def check_repository_metadata() -> None:
    path = ROOT / "repository.yaml"
    if not path.is_file():
        fail("repository.yaml is missing")
        return
    data = top_level_block(read_text(path))
    for key in ("name", "url", "maintainer"):
        if not data.get(key):
            fail(f"repository.yaml is missing the key {key!r}")


def check_integration() -> None:
    manifest_path = INTEGRATION_DIR / "manifest.json"
    if not manifest_path.is_file():
        fail("integration manifest.json is missing")
        return
    try:
        manifest = json.loads(read_text(manifest_path))
    except json.JSONDecodeError as err:
        fail(f"manifest.json is not valid JSON: {err}")
        return
    for key in REQUIRED_MANIFEST_KEYS:
        if key not in manifest:
            fail(f"manifest.json is missing the key {key!r}")
    if manifest.get("domain") != INTEGRATION_DIR.name:
        fail(
            f"manifest domain {manifest.get('domain')!r} does not match "
            f"the folder name {INTEGRATION_DIR.name!r}"
        )
    if not SEMVER.match(str(manifest.get("version", ""))):
        fail(f"manifest version {manifest.get('version')!r} is not a semantic version")
    if manifest.get("config_flow") and not (INTEGRATION_DIR / "config_flow.py").is_file():
        fail("manifest.json enables config_flow but config_flow.py is missing")
    requirements = manifest.get("requirements", [])
    if not isinstance(requirements, list):
        fail("manifest.json requirements must be a list")

    for path in sorted(INTEGRATION_DIR.glob("*.json")) + sorted(
        (INTEGRATION_DIR / "translations").glob("*.json")
    ):
        try:
            json.loads(read_text(path))
        except json.JSONDecodeError as err:
            fail(f"{path.relative_to(ROOT)} is not valid JSON: {err}")


def check_hacs() -> None:
    path = ROOT / "hacs.json"
    if not path.is_file():
        fail("hacs.json is missing")
        return
    try:
        hacs = json.loads(read_text(path))
    except json.JSONDecodeError as err:
        fail(f"hacs.json is not valid JSON: {err}")
        return
    if not isinstance(hacs.get("name"), str) or not hacs["name"].strip():
        fail("hacs.json needs a non-empty name")
    homeassistant = hacs.get("homeassistant")
    if not isinstance(homeassistant, str) or not HA_VERSION.match(homeassistant):
        fail("hacs.json homeassistant must be a Home Assistant version like 2026.11.0")
    if not isinstance(hacs.get("render_readme"), bool):
        fail("hacs.json render_readme must be a boolean")


def check_yaml_files() -> None:
    try:
        import yaml
    except ImportError:
        print("PyYAML is not installed - skipping the YAML syntax check")
        return
    except Exception as err:  # noqa: BLE001 - keep local runs usable
        print(f"PyYAML is unusable - skipping the YAML syntax check: {err}")
        return

    ignore = {".git", ".tmp", "__pycache__", ".venv", "venv"}
    for path in sorted(ROOT.rglob("*.y*ml")):
        if ignore & set(path.relative_to(ROOT).parts):
            continue
        if "pytest-tmp" in str(path) or "tmp-pip" in str(path):
            continue
        try:
            yaml.safe_load(read_text(path))
        except yaml.YAMLError as err:
            fail(f"{path.relative_to(ROOT)} is not valid YAML: {err}")

    for path in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        try:
            workflow = yaml.safe_load(read_text(path))
        except yaml.YAMLError as err:
            fail(f"{path.relative_to(ROOT)} is not valid YAML: {err}")
            continue
        for key in ("name", "jobs"):
            if not isinstance(workflow, dict) or key not in workflow:
                fail(f"{path.relative_to(ROOT)} is missing the workflow key {key!r}")


def main() -> int:
    check_app_layout()
    check_repository_metadata()
    check_integration()
    check_hacs()
    check_yaml_files()

    if not errors:
        print("repository checks passed")
        return 0
    for message in errors:
        print(f"::error::{message}")
        print(f"FAIL: {message}", file=sys.stderr)
    print(f"{len(errors)} check(s) failed", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
