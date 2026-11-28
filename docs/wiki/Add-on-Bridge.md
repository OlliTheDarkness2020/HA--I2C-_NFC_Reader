# Add-on-Bridge

Das Add-on **NFC Reader (I2C) Bridge** gibt dem Core-Container unter Home Assistant OS Zugriff auf I2C und Raspberry Pi GPIO. Die Integration spricht weiterhin das PN532-Protokoll; das Add-on führt nur die Transaktionen aus.

## Warum?

Unter Home Assistant OS sieht der Core-Container `/dev/i2c-1` normalerweise nicht. Das Add-on läuft mit den nötigen Geräten und stellt eine lokale HTTP-API im Supervisor-Netzwerk bereit. Es veröffentlicht **keinen Port ins LAN**.

## Voraussetzungen

- Home Assistant OS auf Raspberry Pi (aarch64) oder amd64
- PN532 im I2C-Modus, üblicherweise `0x24` (36)
- aktiviertes I2C auf dem Host
- für GPIO-Feedback: Zugriff auf das GPIO-Character-Device

## Installation

1. **Einstellungen → Add-ons → Add-on Store**.
2. Drei-Punkte-Menü → **Repositories** → `https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader`.
3. **NFC Reader (I2C) Bridge** installieren.

> [!WARNING]
> Ab Add-on **0.2.0** lautet der interne Slug `nfc_reader_i2c_bridge`, der Hostname `nfc-reader-i2c-bridge`. Das bisherige Add-on wird nicht automatisch ersetzt. Altes Add-on entfernen, neues installieren und die Optionen erneut setzen.
4. Unter **Konfiguration** Geräte und Adresse auswählen.
5. Add-on starten.

## Konfiguration

| Option | Standard | Bedeutung |
|---|---|---|
| `device` | `/dev/i2c-1` | I2C-Gerät |
| `address` | `36` | PN532-Adresse (0x24) |
| `gpio_device` | `/dev/gpiochip0` | GPIO-Character-Device |

Auf dem Raspberry Pi 5 heißt das GPIO-Gerät häufig `/dev/gpiochip4`. Die Auswahl muss zum vorhandenen Gerät passen. Das Add-on öffnet es erst beim ersten GPIO-Feedback.

## Integration verbinden

Normalerweise erkennt Home Assistant das Add-on automatisch und zeigt einen Bestätigungsdialog. Alternativ in der Integration **HAOS-Add-on-Bridge** wählen und die URL eintragen, z. B. `http://nfc-reader-i2c-bridge:8765`.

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
| Add-on startet nicht | I2C-/GPIO-Gerät im Dropdown, `dtparam=i2c_arm=on`, `i2c-dev` |
| Integration findet Bridge nicht | Add-on neu starten; URL manuell eintragen |
| PN532 antwortet nicht | Adresse `36`, Verkabelung, DIP-Schalter |
| GPIO-Feedback fehlt | GPIO-Chip (Pi 5 oft 4), BCM-Pins, Add-on-Logs |

## Versionen

| Komponente | Version |
|---|---|
| Integration | 0.4.3 |
| Add-on | 0.2.0 |

## Nächste Schritte

- [Installation](Installation.md)
- [Hardware](Hardware.md)
- [Fehlerbehebung](Fehlerbehebung.md)