# NFC Reader (I2C) – Wiki

> [!NOTE]
> GitHub Wikis sind für **private Repositories im Free-Plan** nicht verfügbar. Diese Seiten sind die vollständige, versionierte Wiki-Fassung im Repository. Bei GitHub Pro/Team oder einem öffentlichen Repository können sie in den Wiki-Tab übernommen werden.

Willkommen beim **NFC Reader (I2C)**. Die Integration bindet einen PN532-NFC-Leser per I2C in Home Assistant ein. Sie liest UIDs und NDEF-Inhalte, löst Tag-Zuordnungen aus und bietet optionales Buzzer-/LED-Feedback.

## Dokumentation

| Seite | Inhalt |
|---|---|
| [Home](Home.md) | Überblick, Schnellstart und Navigation |
| [Installation](Installation.md) | Marketplace, manuelle Installation, Bridge und Einrichtung |
| [Hardware](Hardware.md) | PN532, Verkabelung, I2C und GPIO-Feedback |
| [Einrichtung und Optionen](Einrichtung-und-Optionen.md) | Setup, Live-Optionen und Debug-Modus |
| [Tag-Zuordnungen](Tag-Zuordnungen.md) | UIDs, Aktionen, NDEF-Filter und Beispiele |
| [Entitäten, Events und Dienste](Entitaeten-Events-und-Dienste.md) | Sensoren, Events, Attribute und `beep` |
| [NDEF](NDEF.md) | Unterstützte Tags, Records, Grenzen und Fehler |
| [Fehlerbehebung](Fehlerbehebung.md) | I2C-, PN532-, NDEF- und Feedback-Probleme |
| [Diagnose](Diagnose.md) | Diagnose-Download und Logs |
| [Add-on-Bridge](Add-on-Bridge.md) | HAOS-Bridge, API und Sicherheit |
| [Entwicklung](Entwicklung.md) | Architektur, Tests und CI |

## Schnellzugriff

- **Neu hier?** → [Installation](Installation.md) und [Schnellstart](Home.md#schnellstart)
- **Kein Leser gefunden?** → [Fehlerbehebung](Fehlerbehebung.md)
- **Tag reagiert nicht?** → [Tag-Zuordnungen](Tag-Zuordnungen.md)
- **Home Assistant OS?** → [Add-on-Bridge](Add-on-Bridge.md)

## Kompatibilität

| Komponente | Stand |
|---|---|
| Integration | `nfc_reader_i2c` 0.4.0 |
| Home Assistant | 2026.11 oder neuer |
| Python | von Home Assistant bereitgestellt (>= 3.14) |
| Getestet mit | Python 3.15, 107 Unit-Tests |
| Add-on | `nfc_reader_i2c_bridge` für Home Assistant OS |

Die maßgebliche, zweisprachige Gesamtdokumentation bleibt die [README](../../README.md).