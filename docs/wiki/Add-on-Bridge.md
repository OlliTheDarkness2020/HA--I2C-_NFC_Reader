# Bridge-App (HAOS)

Die Bridge-App **NFC Reader (I2C) Bridge** gibt dem Core-Container unter Home Assistant OS Zugriff auf I2C und Raspberry Pi GPIO. Die Integration spricht weiterhin das PN532-Protokoll; die Bridge-App führt nur die Transaktionen aus.

## Warum?

Unter Home Assistant OS sieht der Core-Container `/dev/i2c-1` normalerweise nicht. Die Bridge-App läuft mit den nötigen Geräten und stellt eine lokale HTTP-API im Supervisor-Netzwerk bereit. Sie veröffentlicht **keinen Port ins LAN**.

## Voraussetzungen

- Home Assistant OS auf Raspberry Pi (aarch64) oder amd64
- PN532 im I2C-Modus, üblicherweise `0x24` (36)
- aktiviertes I2C auf dem Host
- für GPIO-Feedback: Zugriff auf das GPIO-Character-Device

## Installation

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
3. Unter **Konfiguration** Geräte und Adresse auswählen.
4. Bridge-App starten.

> [!WARNING]
> Ab Bridge-App **0.2.0** lauten der interne Slug `nfc_reader_i2c_bridge` und der Hostname `nfc-reader-i2c-bridge`. Die bisherige Bridge-App wird nicht automatisch ersetzt. Alte Bridge-App entfernen, neue installieren und die Optionen erneut setzen.

## Konfiguration

| Option | Standard | Bedeutung |
|---|---|---|
| `device` | `/dev/i2c-1` | I2C-Gerät |
| `address` | `36` | PN532-Adresse (0x24) |
| `gpio_device` | `/dev/gpiochip0` | GPIO-Character-Device |

Auf dem Raspberry Pi 5 heißt das GPIO-Gerät häufig `/dev/gpiochip4`. Die Auswahl muss zum vorhandenen Gerät passen. Die Bridge-App öffnet es erst beim ersten GPIO-Feedback.

## Integration verbinden

Normalerweise erkennt Home Assistant die Bridge-App automatisch und zeigt einen Bestätigungsdialog. Alternativ in der Integration **HAOS-App-Bridge** wählen und die URL eintragen, z. B. `http://nfc-reader-i2c-bridge:8765`.

## API

Die Integration nutzt JSON über HTTP:

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/health` | Status, API-Version, Bus, Adresse, GPIO-Chip |
| POST | `/v1/i2c/write` | Base64-kodierte PN532-Frames schreiben |
| POST | `/v1/i2c/read` | Frames lesen; Antwort enthält Base64 |
| POST | `/v1/gpio/configure` | BCM-Ausgänge anfordern |
| POST | `/v1/gpio/write` | Logische Pegel setzen |
| POST | `/v1/gpio/close` | GPIO-Handle freigeben |

## Sicherheit

> [!IMPORTANT]
> Keine Authentifizierung, kein LAN-Port, kein `host_network`. Die API ist nur im internen Supervisor-Netz erreichbar und sollte nicht zusätzlich freigegeben werden.

Die Supervisor-API wird nur für die automatische Erkennung benötigt (`hassio_api`).

## Fehlerbehebung

| Problem | Prüfung |
|---|---|
| Bridge-App startet nicht | I2C-/GPIO-Gerät im Dropdown, `dtparam=i2c_arm=on`, `i2c-dev` |
| Integration findet Bridge nicht | Bridge-App neu starten; URL manuell eintragen |
| PN532 antwortet nicht | Adresse `36`, Verkabelung, DIP-Schalter |
| GPIO-Feedback fehlt | GPIO-Chip (Pi 5 oft 4), BCM-Pins, Logs der Bridge-App |

## Versionen

| Komponente | Version |
|---|---|
| Integration | 1.2.0 |
| Bridge-App | 0.2.1 |

## Nächste Schritte

- [Installation](Installation.md)
- [Hardware](Hardware.md)
- [Fehlerbehebung](Fehlerbehebung.md)