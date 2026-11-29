# Installation

Diese Seite führt von der leeren Home-Assistant-Instanz bis zum ersten Tag. Die Reihenfolge gilt für **Home Assistant OS**; bei Supervised/Container entfällt die Bridge-App.

> [!NOTE]
> Home Assistant nennt Add-ons seit Version 2026.2 **Apps**. Der Supervisor verwaltet sie; installiert werden sie über seine CLI (`ha store`). Technische Bezeichner wie der Slug `nfc_reader_i2c_bridge`, die Supervisor-API und `hassio_api` bleiben unverändert.

> [!WARNING]
> **Breaking Change in 0.4.0:** Die Integrationsdomain ist jetzt `nfc_reader_i2c`; die Bridge-App nutzt den Slug `nfc_reader_i2c_bridge` und den Hostnamen `nfc-reader-i2c-bridge`. Bestehende Einträge werden nicht automatisch übernommen. Tag-Zuordnungen notieren, alten Integrationseintrag und alte Bridge-App entfernen, dann neu installieren und einrichten.

## Voraussetzungen

| Komponente | Anforderung |
|---|---|
| Home Assistant | 2026.11 oder neuer |
| Hardware | Raspberry Pi 4/5 mit PN532 im I2C-Modus |
| I2C | aktiviert; Leser unter `0x24` (36) sichtbar |
| Integration | Marketplace (öffentliches Repository) oder manuelle Installation |
| HAOS | optionale Bridge-App `nfc_reader_i2c_bridge` |
| Supervised/Container | Zugriff auf `/dev/i2c-1`, für Pi-GPIO zusätzlich `/dev/gpiochipN` |

Die Integration benötigt nur `smbus2==0.6.1`; Home Assistant installiert die Abhängigkeit beim Einrichten.

## Variante A: Marketplace

Seit Home Assistant 2026.11 ist der frühere HACS als **Marketplace** integriert. Custom-Repositories müssen öffentlich sein; für das Hinzufügen ist eine GitHub-Verbindung erforderlich.

1. **Einstellungen → Marketplace** öffnen.
2. Oben rechts **Über Link hinzufügen** wählen.
3. `https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader` als GitHub-Link eintragen und **Hinzufügen** wählen.
4. Falls nötig, unter **Typ** **Integration** auswählen und erneut **Hinzufügen** wählen.
5. **NFC Reader (I2C)** öffnen und **Installieren** wählen. Die Einrichtung startet normalerweise direkt; sonst **Einstellungen → Geräte & Dienste → Integration hinzufügen**.
6. Falls die Integration nicht sofort erscheint, Home Assistant neu starten.

> [!NOTE]
> `hacs.json` behält seinen Namen; der Marketplace liest diese Metadatendatei weiterhin.

## Variante B: Manuell

1. Den Ordner `custom_components/nfc_reader_i2c` nach `/config/custom_components/nfc_reader_i2c` kopieren.
2. Home Assistant neu starten.
3. Die Integration über **Geräte & Dienste** hinzufügen.

## HAOS: Bridge-App

Unter **Home Assistant OS** kann der Core-Container `/dev/i2c-1` normalerweise nicht selbst öffnen. Die Bridge-App übernimmt I2C und optional GPIO.

1. Das Repository beim Supervisor hinterlegen (Supervisor-CLI, z. B. über das SSH-App):

   ```bash
   ha store add https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader
   ha store reload
   ```

2. Die Bridge-App installieren:

   ```bash
   ha store apps install nfc_reader_i2c_bridge
   ```

   `ha store apps list` zeigt die verfügbaren Apps samt Slug.
3. Unter **Konfiguration** I2C-Gerät, Adresse und GPIO-Gerät auswählen.
4. Bridge-App starten und in der Integration **HAOS-App-Bridge** wählen oder den erkannten Eintrag bestätigen.

Details: [Bridge-App](Add-on-Bridge.md).

## Einrichtung

### Direct I2C

| Feld | Standard | Bedeutung |
|---|---|---|
| I2C-Bus | `1` | `/dev/i2c-1` |
| Adresse | `0x24` | PN532-Standardadresse (dezimal 36) |

### Bridge

Die Bridge-URL wird normalerweise automatisch erkannt, z. B. `http://nfc-reader-i2c-bridge:8765`. Alternativ manuell eintragen. Es gibt keinen LAN-Port und keine Authentifizierung; die API bleibt im Supervisor-Netz.

### Nach dem Setup

1. Prüfen, ob der Binärsensor **Leser** verbunden ist.
2. Einen Tag auflegen und die UID im Sensor **Letzter Tag** ablesen.
3. Eine [Tag-Zuordnung](Tag-Zuordnungen.md) anlegen.

## Optionen

Nach der Einrichtung über **Geräte & Dienste → NFC Reader (I2C) → Konfigurieren** erreichbar. Änderungen greifen sofort, ohne Neustart.

| Option | Standard | Bedeutung |
|---|---|---|
| Debug-Modus | aus | Chip-/NDEF-Daten anzeigen, keine Aktionen/Events/Feedback |
| NDEF lesen | an | NDEF von Type-2-Tags lesen |
| Entprellzeit | `2,0 s` | Mindestabstand für denselben Tag (0–30 s) |
| Rückmeldung | aus | Buzzer/LED über GPIO |
| GPIO-Controller | `PN532` | PN532 oder Raspberry Pi |
| Buzzer-Pin | `keiner` | `P32`/`P34` bzw. `GPIO4`–`GPIO27` |
| LED-Pin | `keiner` | `P32`/`P34` bzw. `GPIO4`–`GPIO27` |
| Pi-GPIO-Chip | `0` | `/dev/gpiochipN`; im Bridge-Modus wählt die Bridge-App |
| Active Low | aus | Ausgänge invertieren |
| Erfolgs-Pulse | `1` | Pulse nach ausgeführter Zuordnung (0–5) |
| Unbekannt-Pulse | `2` | Pulse ohne passende Zuordnung (0–5) |
| Fehler-Pulse | `3` | Pulse bei fehlgeschlagener Aktion (0–5) |
| Pulsdauer | `80 ms` | 20–1000 ms |
| Pause | `80 ms` | 20–1000 ms |

Die vollständige Erklärung steht unter [Einrichtung und Optionen](Einrichtung-und-Optionen.md).

## Debug-Modus

Debug ist der schnellste Weg zur UID:

1. Debug-Modus aktivieren.
2. Tag auflegen und **Letzter Tag** öffnen.
3. `uid_bytes`, `debug` und bei Bedarf `ndef_raw` prüfen.
4. Debug-Modus wieder deaktivieren, dann die Zuordnung anlegen.

> [!IMPORTANT]
> Im Debug-Modus laufen **keine** Zuordnungen, Bus-Events, Event-Entitäten oder Feedback-Muster. Das ist für die Diagnose beabsichtigt.

## Ein Leser pro Adresse

Ein Eintrag pro Bus/Adresse bzw. pro Bridge-URL. Ein zweiter Eintrag mit derselben Adresse oder URL wird abgelehnt.

## Nächste Schritte

- [Hardware](Hardware.md) – Verkabelung und I2C
- [Tag-Zuordnungen](Tag-Zuordnungen.md) – Aktionen hinterlegen
- [Fehlerbehebung](Fehlerbehebung.md) – wenn der Leser fehlt