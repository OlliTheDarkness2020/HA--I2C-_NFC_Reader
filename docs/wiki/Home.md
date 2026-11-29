# NFC Reader (I2C)

<p align="center">
  <img src="../../assets/icon.svg" width="88" height="88" alt="NFC Reader (I2C)">
</p>

**PN532 NFC reader over I2C for Home Assistant** – Tags scannen, NDEF lesen und schreiben sowie lokale Automatisierungen auslösen.

## Überblick

Die Integration `nfc_reader_i2c` verbindet Home Assistant mit einem PN532 im I2C-Modus. Sie pollt passive ISO-14443-A-Tags, liest optional NDEF und führt pro Tag eine oder mehrere Home-Assistant-Aktionen aus.

| Komponente | Aufgabe |
|---|---|
| `custom_components/nfc_reader_i2c` | Integration: PN532-Protokoll, NDEF, Entitäten, Zuordnungen, Feedback |
| `nfc_reader_i2c_bridge` | Optionale HAOS-Bridge-App: I2C- und GPIO-Zugriff über das Supervisor-Netzwerk |

## Schnellstart

1. PN532 auf **I2C** stellen (`SEL0=1`, `SEL1=0`) und mit **3,3 V** verkabeln.
2. I2C aktivieren; `sudo i2cdetect -y 1` muss den Leser unter `24` zeigen.
3. Unter **Home Assistant OS** die [Bridge-App](Add-on-Bridge.md) installieren.
4. Integration über den Marketplace installieren und einrichten.
5. Eine [Tag-Zuordnung](Tag-Zuordnungen.md) anlegen und den Tag auflegen.

## Betriebsarten

| Modus | Typische Installation | I2C-Zugriff |
|---|---|---|
| **Direct I2C** | Supervised oder Container | Der Core-Container öffnet `/dev/i2c-1` selbst. |
| **HAOS-Bridge** | Home Assistant OS | Die Bridge-App öffnet I2C und GPIO. |

## Funktionen

- PN532 über I2C, Bus und Adresse in der GUI konfigurierbar
- Tag-Zuordnungen mit beliebigen Home-Assistant-Aktionen
- NDEF-Text, URI und MIME-Text für NFC Forum Type 2
- NDEF-Schreiben per Dienst mit UID-Prüfung, Testlauf und Read-back-Verifikation
- Optionaler NDEF-Filter pro Zuordnung
- Debug-Modus ohne Aktionen, Events oder Feedback
- Buzzer/LED über PN532-GPIO oder Raspberry Pi GPIO
- Live-Optionen, Diagnose und automatische Wiederverbindung

## Wiki

- [Installation](Installation.md)
- [Hardware](Hardware.md)
- [Einrichtung und Optionen](Einrichtung-und-Optionen.md)
- [Tag-Zuordnungen](Tag-Zuordnungen.md)
- [Entitäten, Events und Dienste](Entitaeten-Events-und-Dienste.md)
- [NDEF](NDEF.md)
- [Fehlerbehebung](Fehlerbehebung.md)
- [Diagnose](Diagnose.md)
- [Bridge-App](Add-on-Bridge.md)
- [Entwicklung](Entwicklung.md)

> [!TIP]
> Unter Home Assistant OS ist die Bridge der empfohlene Weg. Sie vermeidet, dass der Core-Container privilegiert werden muss.