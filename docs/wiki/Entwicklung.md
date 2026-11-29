# Entwicklung

Die Integration ist so aufgebaut, dass Protokoll-, NDEF-, Tag-, Präsenz-, Feedback-, Options- und Mapping-Logik ohne laufende Home-Assistant-Instanz testbar sind.

## Architektur

| Modul | Aufgabe |
|---|---|
| `reader.py` | Polling, NDEF lesen/schreiben, Dispatch, Feedback |
| `pn532.py` | PN532-I2C-Protokoll |
| `ndef_write.py` | NDEF-Encoding und Type-2-Schreibplan |
| `transport.py` | `smbus2`-Transport |
| `bridge.py` | HTTP-Client für die Bridge-App |
| `ndef.py` | NDEF-/Type-2-Parser |
| `tag.py` | UID-Normalisierung und Tag-Modell |
| `presence.py` | Präsenz und Entprellung |
| `feedback.py` | GPIO-Muster |
| `gpio.py` | Raspberry Pi GPIO (Character Device) |
| `mapping.py` | Zuordnung und Aktionsausführung |
| `config_flow.py` | Setup, Optionen, Mapping-Subentries |
| `sensor.py`, `binary_sensor.py`, `event.py`, `button.py` | Entitäten |
| `diagnostics.py` | Diagnose-Download |

## Tests

```bash
python -m pip install -r requirements_test.txt
python -m pytest tests -q
python -m compileall -q custom_components
```

Die Tests importieren die Integrationsmodule über einen Paket-Stub, damit `__init__.py` nicht Home Assistant benötigt. Getestet mit Python 3.15; die Integration selbst läuft auf der von Home Assistant 2026.11 bereitgestellten Python-Version.

Aktueller Stand: **144 Tests**. Ein vollständiger Home-Assistant-Start und echte Hardwaretests benötigen einen Raspberry Pi.

## GitHub Actions

| Workflow | Aufgabe |
|---|---|
| `ci.yml` | Pytest und `compileall` auf Python 3.14, Hassfest und Marketplace-Validierung |

Die Marketplace-Validierung nutzt die offizielle `hacs/action`.

## Projektstruktur

```text
.github/workflows/     CI
custom_components/nfc_reader_i2c/
  __init__.py          Setup, Services, Runtime Data
  config_flow.py       Setup, Optionen, Mapping-Subentries
  reader.py            Polling, NDEF lesen/schreiben, Dispatch, Feedback
  pn532.py             PN532-Protokoll
  ndef_write.py        NDEF-Encoding und Type-2-Schreibplan
  transport.py         smbus2-Transport
  bridge.py            HTTP-Client für die Bridge
  ndef.py              NDEF-/Type-2-Parser
  tag.py               UID und Tag-Modell
  presence.py          Präsenz und Entprellung
  feedback.py          GPIO-Muster
  gpio.py              Pi-GPIO
  mapping.py           Zuordnungen und Aktionen
  sensor.py            Letzter Tag
  binary_sensor.py     Verbindung
  event.py             Scan-Event
  button.py            Signal testen
  diagnostics.py       Diagnose
nfc_reader_i2c_bridge/   HAOS-Bridge-App
tests/                 Unit-Tests ohne Home Assistant
docs/wiki/             Diese Wiki-Seiten
```

## Änderungen

1. Code und Tests anpassen.
2. `python -m pytest tests -q` lokal ausführen.
3. README/Wiki bei sichtbaren Änderungen aktualisieren.
4. Version in `manifest.json` und ggf. `config.yaml` der Bridge-App erhöhen.
5. Prüfen, ob Hassfest und Marketplace-Validierung grün sind.

## Nächste Schritte

- [Home](Home.md)
- [Diagnose](Diagnose.md)
- [Bridge-App](Add-on-Bridge.md)
