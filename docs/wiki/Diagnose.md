# Diagnose

Die Integration kann einen JSON-Diagnosebericht erzeugen. Er ist für Fehlerberichte gedacht und bündelt den Zustand, ohne dass Optionen einzeln abgefragt werden müssen.

## Herunterladen

**Einstellungen → Geräte & Dienste → NFC Reader (I2C) → Diagnose** (drei Punkte) → **Diagnose herunterladen**.

## Inhalt

| Bereich | Inhalt |
|---|---|
| Eintrag | Daten und Optionen des Eintrags |
| Firmware | Rohdaten und Version des PN532 |
| Verbindung | Status |
| Letzter Scan | Tag-Typ, ATQA/SAK, NDEF-Größe und -Fehler; UID und NDEF-Inhalte redigiert |
| Letzte Zuordnung | redigiert |
| UIDs | redigiert |
| Zuordnungen | Aktivierungsstatus; UID, Titel, Aktionen und NDEF-Filter redigiert |

## Sensible Daten

> [!WARNING]
> Aktionen, Tag-UIDs, NDEF-Text, NDEF-URI, NDEF-Rohdaten und NDEF-Filter werden vor der Ausgabe durch `**REDACTED**` ersetzt. Entry-Daten, Optionen, Firmware und Status bleiben sichtbar. Vor dem Teilen prüfen, ob diese Metadaten sensible Angaben enthalten.

## Wann hilft sie?

- Der Leser wird nicht gefunden.
- Eine Zuordnung reagiert nicht.
- NDEF-Daten fehlen oder sind falsch.
- Die Bridge ist verbunden, aber der PN532 antwortet nicht.
- Ein Fehlerbericht soll vollständige Zustandsdaten enthalten.

## Debug-Modus

Für NDEF- und Chip-Details zusätzlich den Debug-Modus aktivieren. Dann enthält der Sensor **Letzter Tag** `debug`, `uid_bytes` und `ndef_raw`. Der Debug-Modus führt keine Aktionen, Events oder Feedback aus.

## Logs

Ergänzend zu **Einstellungen → System → Protokolle** die Protokolle der Bridge-App prüfen, wenn die Bridge verwendet wird. Nach `nfc_reader_i2c` filtern.

## Nächste Schritte

- [Fehlerbehebung](Fehlerbehebung.md)
- [NDEF](NDEF.md)