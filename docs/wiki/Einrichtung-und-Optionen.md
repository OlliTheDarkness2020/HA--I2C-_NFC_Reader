# Einrichtung und Optionen

Die Einrichtung legt den Reader an; die Optionen steuern das laufende Verhalten. Änderungen an den Optionen greifen sofort, ohne Neustart oder Reload.

## Optionen öffnen

**Einstellungen → Geräte & Dienste → NFC Reader (I2C) → Konfigurieren**.

## Übersicht

| Option | Standard | Werte | Wirkung |
|---|---|---|---|
| Debug-Modus | aus | an/aus | Zeigt Rohdaten; deaktiviert Zuordnungen, Events und Feedback |
| NDEF lesen | an | an/aus | Liest NDEF-Nachrichten von Type-2-Tags |
| Entprellzeit | `2,0 s` | 0–30 s, Schritt 0,5 s | Mindestabstand für denselben Tag |
| Rückmeldung | aus | an/aus | Aktiviert Buzzer/LED-Muster |
| GPIO-Controller | `PN532` | `PN532`, `Raspberry Pi` | Quelle der Feedback-Pins |
| Rückmeldungsart | `Buzzer und LED` | `Buzzer und LED`, `Nur LED`, `Script` | Ob Buzzer, nur LED oder ein Script die Rückmeldung gibt |
| Buzzer-Pin | `keiner` | `P32`, `P34`, `GPIO4`–`GPIO27` | Pin für Buzzer |
| LED-Pin | `keiner` | `P32`, `P34`, `GPIO4`–`GPIO27` | Pin für LED |
| LED 2 – Pin | `keiner` | `GPIO4`–`GPIO27` | Optionaler Pin für die zweite LED |
| LED 2 – Bedeutung | – | `OK`, `Unbekannter Tag`, `Fehler`, `Störung` | Wird im zweiten Schritt abgefragt, sobald ein Pin gesetzt ist |
| LED 3 – Pin | `keiner` | `GPIO4`–`GPIO27` | Optionaler Pin für die dritte LED |
| LED 3 – Bedeutung | – | `OK`, `Unbekannter Tag`, `Fehler`, `Störung` | Wird im zweiten Schritt abgefragt, sobald ein Pin gesetzt ist |
| Pi-GPIO-Chip | `0` | 0–7 | `/dev/gpiochipN` im Direct-Modus |
| Active Low | aus | an/aus | Invertiert die Ausgangspegel |
| Erfolgs-Pulse | `1` | 0–5 | Muster nach ausgeführter Zuordnung |
| Unbekannt-Pulse | `2` | 0–5 | Muster ohne passende Zuordnung |
| Fehler-Pulse | `3` | 0–5 | Muster bei fehlgeschlagener Aktion |
| Pulsdauer | `80 ms` | 20–1000 ms | Länge eines Pulses |
| Pause | `80 ms` | 20–1000 ms | Pause zwischen Pulsen |

## Zweite und dritte LED

LED 2 und LED 3 sind optional und hängen immer an Raspberry-Pi-GPIOs (direkt oder über die Bridge), auch wenn Buzzer und LED 1 die PN532-Pins nutzen.

Die Bedeutung wird erst auf der zweiten Seite der Optionen abgefragt, und nur für LEDs mit einem Pin. Für eine neue LED ist `OK` vorausgewählt.

| Bedeutung | Verhalten |
|---|---|
| OK | Pulsmuster nach einer ausgeführten Zuordnung |
| Unbekannter Tag | Pulsmuster, wenn keine Zuordnung passt |
| Fehler | Pulsmuster, wenn eine Aktion fehlschlägt |
| Störung | Dauerlicht, solange der Leser nicht erreichbar ist; aus nach der Wiederverbindung |

Pulsanzahl, Pulsdauer und Pause gelten wie bei Buzzer und LED 1. Die Störungs-LED bleibt auch im Debug-Modus aktiv, weil sie den Hardwarezustand anzeigt.

## Debug-Modus

Der Debug-Modus ist für die Inbetriebnahme gedacht:

- Polling und NDEF-Lesen laufen weiter.
- **Letzter Tag** wird aktualisiert und erhält `debug`, `uid_bytes` und `ndef_raw`.
- Es werden **keine** Zuordnungen ausgeführt.
- Es werden **keine** Bus- oder Event-Entitäten-Events ausgelöst.
- Es wird **kein** Feedback gespielt.

Ablauf: Debug aktivieren → Tag auflegen → UID ablesen → Debug deaktivieren → Zuordnung anlegen.

## NDEF-Lesen

Ist NDEF deaktiviert, werden keine NDEF-Daten gelesen. Zuordnungen mit NDEF-Filter können dann nicht matchen; Zuordnungen ohne Filter funktionieren weiter.

NDEF-Fehler blockieren den Scan nicht. Sie stehen im Attribut `ndef_error`. Details: [NDEF](NDEF.md).

## Entprellung

Solange derselbe Tag auf dem Leser bleibt, wird er nicht erneut ausgelöst. Erst nach Entfernen, erneutem Auflegen und Ablauf der Entprellzeit startet er wieder.

| Ziel | Einstellung |
|---|---|
| Ruhiger Betrieb, versehentliche Doppelauslösung vermeiden | `2,0 s` oder höher |
| Schnelle Wiederholung | niedriger, z. B. `0,5 s` |
| Tag soll nur einmal reagieren | hoch, z. B. `10 s` |

## Feedback

| Controller | Pins | Voraussetzung |
|---|---|---|
| `PN532` | `P32`/`P34` | PN532-GPIOs; P32 ggf. REQ/Wakeup |
| `Raspberry Pi` | `GPIO4`–`GPIO27` | Zugriff auf `/dev/gpiochipN` |

Im Bridge-Modus wählt die Bridge-App den GPIO-Chip; die Option **Pi-GPIO-Chip** wird dort ignoriert. Die Integration sendet logische Pegel.

### Rückmeldungsart

| Art | Verhalten |
|---|---|
| `Buzzer und LED` | Buzzer und LED 1 pulsieren, Zusatz-LEDs signalisieren ihre Bedeutung (Standard) |
| `Nur LED` | Wie `Buzzer und LED`, aber der Buzzer bleibt aus |
| `Script` | Keine GPIO-Pulse; stattdessen läuft das passende Script (dritter Schritt der Optionen) |

### Muster

| Ereignis | Standard |
|---|---|
| Zuordnung ausgeführt | 1 Puls |
| Keine Zuordnung | 2 Pulse |
| Aktion fehlgeschlagen | 3 Pulse |

Der Button **Signal testen** und der Dienst `nfc_reader_i2c.beep` verwenden das Erfolgsmuster. Ohne aktivierte Rückmeldung ist beides ein No-op; bei der Art `Script` läuft stattdessen das Erfolgs-Script.

Eine LED mit der Bedeutung **Störung** bleibt in jeder Rückmeldungsart aktiv, auch bei `Script`, weil sie den Hardwarezustand des Lesers anzeigt.

### Script-Rückmeldung

Bei der Art `Script` fragt ein dritter Schritt der Optionen je Ereignis eine Script-Entität ab: Erfolg, unbekannter Tag und Fehler. Ein leeres Feld bedeutet, dass für dieses Ereignis kein Script läuft; mindestens ein Script muss gesetzt sein.

Das Script wird über `script.turn_on` gestartet, ohne den Lesevorgang zu blockieren. Es erhält die Tag-Daten als Variablen: `tag_id`, `uid`, `tag_type`, `atqa`, `sak`, `timestamp`, `ndef_text`, `ndef_uri`, `ndef_records`, `ndef_size`, `ndef_error`, `mapped`, `mapping` sowie `pattern` mit dem ausgelösten Muster (`success`, `unknown` oder `error`).

Beispiel:

```yaml
alias: NFC-Tag angelernt
sequence:
  - action: notify.persistent_notification
    data:
      title: "Tag erkannt"
      message: "{{ pattern }}: {{ tag_id }}"
```

## Direct I2C vs. Bridge

| Einstellung | Direct I2C | Bridge |
|---|---|---|
| Bus/Adresse | in der Integration | in der Bridge-App |
| Pi-GPIO-Chip | in der Integration | in der Bridge-App |
| Feedback-Pins | in der Integration | in der Integration, Ausführung in der Bridge-App |

## Nächste Schritte

- [Tag-Zuordnungen](Tag-Zuordnungen.md)
- [Entitäten, Events und Dienste](Entitaeten-Events-und-Dienste.md)
- [Fehlerbehebung](Fehlerbehebung.md)