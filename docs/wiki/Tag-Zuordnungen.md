# Tag-Zuordnungen

Eine Tag-Zuordnung verbindet eine UID mit einer oder mehreren Home-Assistant-Aktionen. Zuordnungen sind **Config Subentries** des Integrationseintrags und werden in der GUI verwaltet.

## Zuordnung anlegen

1. **Einstellungen → Geräte & Dienste → NFC Reader (I2C)** öffnen.
2. **Tag-Zuordnung hinzufügen** wählen.
3. UID aus den zuletzt gesehenen Tags auswählen oder manuell eingeben.
4. Eine oder mehrere Aktionen über den Aktionsselektor hinzufügen.
5. Optional einen NDEF-Filter setzen.
6. **Aktiv** lassen und speichern.

## Felder

| Feld | Bedeutung |
|---|---|
| Tag-UID | 8, 14 oder 20 Hex-Zeichen (4, 7 oder 10 Byte), optional mit `:` oder `-` |
| Aktionen | Beliebige Home-Assistant-Aktionen, z. B. `light.turn_on` |
| NDEF-Filter | Optionaler, case-insensitiver Teilstring in NDEF-Text oder -URI |
| Aktiv | Deaktivierte Zuordnungen bleiben erhalten, lösen aber nicht aus |

Die UID wird normalisiert gespeichert: Großbuchstaben, ohne Trennzeichen. Sie kann nachträglich **nicht** geändert werden. Für einen anderen Tag eine neue Zuordnung anlegen. Doppelte UIDs werden abgelehnt.

## Auswahl bei einem Scan

Die erste **aktive** Zuordnung gewinnt, deren UID passt und deren NDEF-Filter – falls gesetzt – zutrifft.

| Situation | Ergebnis |
|---|---|
| UID passt, kein Filter | Zuordnung wird ausgeführt |
| UID passt, Filter passt | Zuordnung wird ausgeführt |
| UID passt, Filter passt nicht | nächste Zuordnung prüfen |
| NDEF deaktiviert/keine Daten | nur Zuordnungen ohne Filter können passen |
| Keine Zuordnung | Bus-Event `nfc_reader_i2c_unknown_tag` |

## NDEF-Filter

Der Filter ist ein **case-insensitiver Teilstring** und wird gegen den zusammengeführten NDEF-Text und die NDEF-URI geprüft. Ein leerer Filter bedeutet: nur UID zählt.

Beispiele:

| Filter | Passt bei |
|---|---|
| `Flur` | Text `Flurlicht`, URI `.../flur` |
| `https://example.com` | URI mit diesem Präfix |
| `tuer` | Text `Tür` (case-insensitiv) |

## Aktionen und Variablen

Die Aktionen erhalten dieselben Werte wie das Bus-Event:

- `tag_id`, `uid`, `tag_type`, `atqa`, `sak`, `timestamp`
- `ndef_text`, `ndef_uri`, `ndef_records`, `ndef_size`, `ndef_error`
- `mapped`, `mapping`

Beispiel:

```yaml
- action: notify.persistent_notification
  data:
    title: "NFC-Tag"
    message: "Tag {{ tag_id }} wurde gescannt (NDEF: {{ ndef_text or 'keine' }})."
```

## Beispiele

### Licht schalten

```yaml
- action: light.turn_on
  target:
    entity_id: light.flur
  data:
    brightness_pct: 70
```

### Szene starten

```yaml
- action: scene.turn_on
  target:
    entity_id: scene.abend
```

### Nur bei bestimmtem NDEF-Text

1. Zuordnung mit UID anlegen.
2. NDEF-Filter z. B. auf `Garage` setzen.
3. Aktion `cover.open_cover` hinterlegen.

## Alternative: Events

Statt einer Zuordnung kann eine Automatisierung auf das Event der Event-Entität oder auf ein Bus-Event reagieren. Das ist sinnvoll, wenn die Logik in YAML/Automatisierungen bleiben soll.

> [!WARNING]
> Nicht dieselbe Aktion sowohl in der Zuordnung als auch über ein Bus-Event auslösen – sonst läuft sie doppelt.

Beispiele: [Entitäten, Events und Dienste](Entitaeten-Events-und-Dienste.md).

## Debug

Im Debug-Modus werden Zuordnungen nicht ausgeführt. Für die UID-Ermittlung ist das der einfachste Weg; danach Debug deaktivieren.

## Nächste Schritte

- [Entitäten, Events und Dienste](Entitaeten-Events-und-Dienste.md)
- [NDEF](NDEF.md)
- [Fehlerbehebung](Fehlerbehebung.md)