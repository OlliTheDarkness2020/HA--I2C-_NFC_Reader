# NDEF

Der Reader liest NDEF-Nachrichten von **NFC Forum Type 2**-Tags und kann seit Version 1.3.0 einen Text- oder URI-Record schreiben. Typische Vertreter sind NTAG213/215/216 und Mifare Ultralight.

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
- MIME-, mehrere oder gechunkte Records beim Schreiben
- gleichzeitiges Beschreiben mehrerer Tags

## Grenzen

| Grenze | Wert |
|---|---|
| Maximale NDEF-Daten | 1008 Byte |
| Lese-Timeout pro Tag | 2 Sekunden |
| Schreib-Timeout | 5–60 Sekunden, Standard 20 |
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

Seit Version 1.3.0 kann die Integration **einen** Text- oder URI-Record direkt schreiben. Der Dienst `nfc_reader_i2c.write_tag` benötigt die **UID des Ziel-Tags**; ein anderer Tag wird nicht beschrieben. Der Tag muss während des gesamten Vorgangs am Leser liegen.

```yaml
action: nfc_reader_i2c.write_tag
data:
  tag_id: "04:A2:B3:C4"
  text: "Hallo"
  language: de
response_variable: result
```

Statt `text` kann genau eines von `text` oder `uri` angegeben werden. `dry_run: true` prüft Tag und Nutzlast ohne zu schreiben. Nach dem Schreiben wird der NDEF-TLV byteweise zurückgelesen; `result.verified` ist nur bei Übereinstimmung `true`.

Nur Administratoren dürfen den Dienst aufrufen. Der Dienst schreibt **nur den NDEF-Bereich ab Seite 4** und fasst UID-, Capability-Container-, Lock- und OTP-Seiten nicht an. Vorhandene NDEF-Daten werden ersetzt. Weitere TLVs vor der NDEF-Nachricht werden nur mit `force: true` überschrieben. Bei einem Abbruch kann der Tag teilweise beschrieben sein; die Fehlermeldung nennt die bereits geschriebenen Seiten. Es gibt keine automatischen Schreib-Wiederholungen.

> [!WARNING]
> Schreiben ist destruktiv. Zuerst `dry_run: true` verwenden, den Tag ruhig halten und `force` nur nach einer Sicherung einsetzen.

## Nächste Schritte

- [Tag-Zuordnungen](Tag-Zuordnungen.md)
- [Fehlerbehebung](Fehlerbehebung.md)
- [Diagnose](Diagnose.md)