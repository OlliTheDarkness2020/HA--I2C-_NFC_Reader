# NDEF

Der Reader liest NDEF-Nachrichten von **NFC Forum Type 2**-Tags. Typische Vertreter sind NTAG213/215/216 und Mifare Ultralight.

## Unterstützte Records

| Record | Unterstützung |
|---|---|
| Text | UTF-8 und UTF-16, inkl. Sprachcode |
| URI | alle NFC-Forum-Präfixe |
| MIME | `text/*` |
| Mehrere Records | ja; erster Text und erste URI zusätzlich als `ndef_text`/`ndef_uri` |

## Nicht unterstützt

- Mifare Classic (NDEF ohne Schlüssel nicht lesbar)
- NFC Forum Type 4 / DESFire / JavaCard
- verschachtelte oder gechunkte NDEF-Nachrichten
- dauerhaftes Sperren (Lock) von Tags

## Grenzen

| Grenze | Wert |
|---|---|
| Maximale NDEF-Daten | 1008 Byte |
| Zeitlimit pro Tag | 2 Sekunden |
| NDEF-Fehler | blockieren den Scan nicht |

## Aktivierung

Die Option **NDEF lesen** ist standardmäßig an. Ist sie aus, bleiben `ndef_*` leer und Zuordnungen mit NDEF-Filter können nicht matchen.

## Filter

Der NDEF-Filter einer Zuordnung ist ein **case-insensitiver Teilstring** über den zusammengeführten NDEF-Text und die NDEF-URI.

| Tag-Inhalt | Filter | Passt |
|---|---|---|
| Text `Flurlicht` | `flur` | ja |
| URI `https://example.com/tuer` | `example.com` | ja |
| Text `Küche` | `flur` | nein |

## Fehler

NDEF-Fehler stehen im Attribut `ndef_error` und im Diagnose-Download. Mögliche Werte:

`unsupported_tag_type`, `no_ndef`, `invalid_cc`, `unsupported_cc_version`, `read_protected`, `cc_truncated`, `tlv_truncated`, `record_truncated`, `chunked_not_supported`, `uri_prefix_invalid`, `text_truncated`, `uri_truncated`, `timeout`, `read_error`

| Fehler | Typische Ursache |
|---|---|
| `unsupported_tag_type` | Kein Type-2-Tag |
| `no_ndef` | Tag nicht NDEF-formatiert |
| `read_protected` | Tag schreibgeschützt/gesperrt |
| `timeout` | Tag zu kurz aufgelegt oder instabil |
| `chunked_not_supported` | Gechunkte NDEF-Nachricht |

## Debug

Bei NDEF-Problemen:

1. Debug-Modus aktivieren.
2. Tag auflegen.
3. `ndef_error`, `ndef_raw`, `ndef_records` und `ndef_size` prüfen.
4. Tag ggf. neu beschreiben oder ein anderes Type-2-Tag testen.

## NDEF schreiben

Der Dienst `nfc_reader_i2c.write_tag` schreibt eine NDEF-Nachricht auf den aufgelegten Tag.

```yaml
action: nfc_reader_i2c.write_tag
data:
  text: Flurlicht
  uri: https://example.com/flur
  language: de
  timeout: 10
```

| Feld | Bedeutung |
|---|---|
| `text` | Optionaler Text-Record |
| `uri` | Optionaler URI-Record |
| `language` | Sprachcode des Text-Records, Standard `de` |
| `tag_id` | Optional: nur diesen Tag beschreiben |
| `timeout` | Wartezeit auf einen passenden Tag in Sekunden (1–60) |

Ablauf:

1. Der Dienst sucht bis `timeout` Sekunden nach einem Type-2-Tag mit passender UID.
2. Er liest den Capability Container (Seite 3) und berechnet die nutzbare Kapazität.
3. Passt die Nachricht nicht, bricht er mit `too_large` ab, ohne zu schreiben.
4. Er schreibt die Seiten ab Seite 4 und liest sie anschließend zurück.
5. Erst wenn der Rückvergleich stimmt, meldet er Erfolg und spielt das Erfolgsmuster.

Der Schreibvorgang löst selbst kein Scan-Event aus: Ein gerade beschriebener Tag startet nicht sofort seine Zuordnung, sonst würde eine Automatisierung, die den Tag beschreibt, sich selbst erneut auslösen.

Die Antwort enthält `tag_id`, `pages_written`, `bytes_written` und `capacity`.

Schreibfehler: `no_content`, `text_empty`, `uri_empty`, `language_invalid`, `too_large`, `unsupported_tag_type`, `tag_not_found`, `tag_mismatch`, `read_protected`, `invalid_cc`, `unsupported_cc_version`, `no_ndef`, `read_error`, `write_failed`, `verify_failed`.

> [!WARNING]
> Sobald ein Tag passt, überschreibt der Dienst dessen kompletten NDEF-Bereich. Mit `tag_id` wird verhindert, dass ein versehentlich aufgelegter fremder Tag beschrieben wird.

## Nächste Schritte

- [Tag-Zuordnungen](Tag-Zuordnungen.md)
- [Fehlerbehebung](Fehlerbehebung.md)
- [Diagnose](Diagnose.md)