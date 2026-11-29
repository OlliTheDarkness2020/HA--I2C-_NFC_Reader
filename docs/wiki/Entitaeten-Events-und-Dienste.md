# Entitäten, Events und Dienste

Nach der Einrichtung entstehen Entitäten, ein Event und zwei Dienste. **Entitäts-IDs hängen von Gerätename und UI-Sprache ab**; die folgenden IDs sind Beispiele aus einer deutschen Installation.

## Entitäten

| Entität | Typ | Bedeutung |
|---|---|---|
| `sensor.nfc_reader_i2c_letzter_tag` | Sensor | UID des zuletzt erkannten Tags |
| `binary_sensor.nfc_reader_i2c_leser` | Binärsensor | Verbindung zum PN532 |
| `event.nfc_reader_i2c_tag_scan` | Event | `scanned` oder `unknown_tag` |
| `button.nfc_reader_i2c_signal_testen` | Button | Spielt das Erfolgsmuster |

In einer englischen UI heißen die IDs z. B. `sensor.nfc_reader_i2c_last_tag`, `binary_sensor.nfc_reader_i2c_reader`, `event.nfc_reader_i2c_tag_scan` und `button.nfc_reader_i2c_test_signal`.

## Sensor „Letzter Tag“

Der Zustand ist die UID mit Doppelpunkten, z. B. `04:A2:B3:C4`.

| Attribut | Inhalt |
|---|---|
| `tag_id` | UID mit Doppelpunkten |
| `tag_type` | Erkannter Tag-Typ, z. B. `Mifare Ultralight / NTAG` |
| `atqa` | ATQA als Hex-String |
| `sak` | SAK als Hex-String |
| `scanned_at` | Zeitstempel (ISO 8601) |
| `mapping` | Titel der verwendeten Zuordnung oder `null` |
| `ndef_text` | Erster NDEF-Text |
| `ndef_uri` | Erste NDEF-URI |
| `ndef_size` | Größe der NDEF-Nachricht in Byte |
| `ndef_error` | NDEF-Fehler oder `null` |
| `ndef_records` | Liste der Records mit Typ, Text, URI, Sprache, MIME, Payload-Hex |
| `debug` | Nur im Debug-Modus: `true` |
| `uid_bytes` | Nur im Debug-Modus: UID als Hex ohne Trennzeichen |
| `ndef_raw` | Nur im Debug-Modus: rohe NDEF-Nachricht als Hex |

## Event-Entität

Die Event-Entität feuert außerhalb des Debug-Modus:

| `event_type` | Bedeutung |
|---|---|
| `scanned` | Eine Zuordnung wurde gefunden und ausgeführt |
| `unknown_tag` | Keine Zuordnung passt |

Beispiel:

```yaml
alias: NFC-Tag im Flur
triggers:
  - trigger: state
    entity_id: event.nfc_reader_i2c_tag_scan
conditions:
  - condition: template
    value_template: "{{ trigger.to_state.attributes.event_type == 'scanned' }}"
actions:
  - action: light.turn_on
    target:
      entity_id: light.flur
mode: single
```

## Bus-Events

| Event | Wann |
|---|---|
| `nfc_reader_i2c_tag_scanned` | Zuordnung gefunden; Aktion wird ausgeführt |
| `nfc_reader_i2c_unknown_tag` | Keine Zuordnung passt |

Payload (Auszug):

```json
{
  "tag_id": "04:A2:B3:C4",
  "uid": "04A2B3C4",
  "tag_type": "Mifare Ultralight / NTAG",
  "atqa": "0x0044",
  "sak": "0x00",
  "timestamp": "2026-01-02T03:04:05+00:00",
  "ndef_text": "Hallo",
  "ndef_uri": null,
  "ndef_size": 12,
  "ndef_records": [],
  "ndef_error": null,
  "mapped": true,
  "mapping": "04:A2:B3:C4"
}
```

Beispiel-Automatisierung:

```yaml
alias: NFC-Tag 04:A2:B3:C4
triggers:
  - trigger: event
    event_type: nfc_reader_i2c_tag_scanned
    event_data:
      tag_id: "04:A2:B3:C4"
actions:
  - action: light.turn_on
    target:
      entity_id: light.flur
mode: single
```

> [!WARNING]
> Wenn die Zuordnung bereits dieselbe Aktion ausführt, nicht zusätzlich über das Bus-Event auslösen.

## Dienst `nfc_reader_i2c.beep`

```yaml
action: nfc_reader_i2c.beep
data:
  pattern: success   # success | unknown | error
```

Der Dienst spielt das Muster auf allen eingerichteten Lesern. Ohne aktivierte Rückmeldung oder ohne konfigurierte Pins ist er ein No-op. Der Button **Signal testen** nutzt `success`.

## Dienst `nfc_reader_i2c.write_tag`

Schreibt **einen** Text- oder URI-Record auf einen NFC Forum Type-2-Tag. Die Ziel-UID ist Pflicht; ein anderer Tag wird nicht beschrieben.

```yaml
action: nfc_reader_i2c.write_tag
data:
  tag_id: "04:A2:B3:C4"
  text: "Hallo"
  language: de
  timeout: 20          # 5–60 Sekunden
response_variable: result
```

Für eine URI `uri: "https://example.com"` statt `text` verwenden. `dry_run: true` prüft ohne zu schreiben, `force: true` erlaubt das Überschreiben weiterer TLVs vor der NDEF-Nachricht. Die Antwort enthält `tag_id`, `capacity`, `bytes`, `padded_bytes`, `pages`, `dry_run` und `verified`. Nur Administratoren dürfen den Dienst aufrufen. Der Dienst schreibt nur ab Seite 4 und liest den TLV anschließend zur Kontrolle zurück.

> [!WARNING]
> Schreiben ist destruktiv. Zuerst `dry_run: true` verwenden, den Tag ruhig halten und `force` nur nach einer Sicherung einsetzen. Bei einem Abbruch kann der Tag teilweise beschrieben sein.

## Variablen in Zuordnungs-Aktionen

Die Aktionen einer Zuordnung erhalten dieselben Werte wie das Bus-Event:

- `tag_id`, `uid`, `tag_type`, `atqa`, `sak`, `timestamp`
- `ndef_text`, `ndef_uri`, `ndef_records`, `ndef_size`, `ndef_error`
- `mapped`, `mapping`

## Debug-Modus

Im Debug-Modus werden **keine** Event-Entitäten-Events und **keine** Bus-Events ausgelöst. Der Sensor wird aktualisiert und um Debug-Attribute ergänzt.

## Nächste Schritte

- [Tag-Zuordnungen](Tag-Zuordnungen.md)
- [NDEF](NDEF.md)
- [Diagnose](Diagnose.md)