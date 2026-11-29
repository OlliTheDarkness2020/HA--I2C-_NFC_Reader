# NFC Reader (I2C) Bridge

Diese Home-Assistant-OS-Bridge-App stellt dem PN532-Leser I2C und dem Raspberry Pi
GPIO-Rückmeldungen über das interne Supervisor-Netzwerk bereit. Die eigentliche
PN532-Logik, NDEF-Auswertung, Tag-Zuordnungen und der Debug-Modus bleiben in der
Integration **NFC Reader (I2C)**.

## Voraussetzungen

- Home Assistant OS auf einem Raspberry Pi (aarch64) oder einem amd64-System
- PN532 im I2C-Modus, üblicherweise Adresse `0x24` (36)
- I2C muss auf dem Host aktiviert sein
- Für GPIO-Feedback: Zugriff auf das GPIO-Character-Device

### I2C auf Home Assistant OS aktivieren

1. Die Boot-Partition des Raspberry Pi öffnen (bei HAOS z. B. über den
   File-Editor oder ein Zweitsystem).
2. In `config.txt` folgende Zeile ergänzen:

   ```ini
   dtparam=i2c_arm=on
   ```

3. Auf der Boot-Partition `CONFIG/modules/i2c-dev` mit dem Inhalt `i2c-dev`
   anlegen oder `/etc/modules-load.d/i2c-dev.conf` ergänzen.
4. Neu starten und prüfen, ob `/dev/i2c-1` vorhanden ist.

Die genauen Pfade unterscheiden sich je nach HAOS-Version. Entscheidend ist,
dass der Kernel das I2C-Gerät bereitstellt und die Bridge-App es im
Geräte-Dropdown auswählen kann.

## Installation

1. In Home Assistant **Einstellungen → Apps → App installieren** öffnen.
2. Drei-Punkte-Menü → **Repositories** → Repository-URL
   `https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader` hinzufügen.
3. **NFC Reader (I2C) Bridge** installieren.

   > [!TIP]
   > Wird die App nicht angezeigt, unter **Apps** die Repository-Liste neu laden oder Home Assistant neu starten.

4. Unter **Konfiguration** das I2C-Gerät (`/dev/i2c-1`), die Adresse (`36`)
   und das GPIO-Gerät (`/dev/gpiochip0`) auswählen.
5. Bridge-App starten. Sie meldet sich bei der Integration automatisch an.

> [!WARNING]
> Ab Bridge-App **0.2.0** lautet der interne Slug `nfc_reader_i2c_bridge`, der Hostname `nfc-reader-i2c-bridge`. Die bisherige Bridge-App wird nicht automatisch ersetzt. Alte Bridge-App entfernen, neue installieren und die Optionen erneut setzen.

Der Marketplace installiert nur die Integration. Die Bridge-App wird immer über
**Einstellungen → Apps** installiert; beide Installationen verwenden dasselbe Repository.

### Raspberry Pi 5

Beim Raspberry Pi 5 heißt das GPIO-Character-Device häufig `/dev/gpiochip4`
statt `/dev/gpiochip0`. Die Auswahl im Dropdown muss zum tatsächlich
vorhandenen Gerät passen; die Bridge-App öffnet es erst beim ersten
GPIO-Feedback.

## Integration verbinden

Normalerweise erkennt Home Assistant die Bridge-App automatisch und zeigt einen
Bestätigungsdialog. Alternativ in der Integration **HAOS-App-Bridge** wählen
und die von der Bridge-App angezeigte URL eintragen, z. B.
`http://nfc-reader-i2c-bridge:8765`. Der Hostname steht auf der App-Seite.

Es gibt keine Portfreigabe ins LAN. Die API ist nur über das interne
Supervisor-Netzwerk erreichbar. Eine Authentifizierung ist für diese lokale
Brücke nicht vorgesehen; die Bridge-App sollte nicht mit `host_network` oder
zusätzlichen Portfreigaben betrieben werden. Die Supervisor-API wird nur für
die automatische Erkennung durch die Integration benötigt.

## API

Die Integration nutzt ausschließlich JSON über HTTP:

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/health` | Status, API-Version, Bus, Adresse und GPIO-Chip |
| POST | `/v1/i2c/write` | Base64-kodierte PN532-Frames schreiben |
| POST | `/v1/i2c/read` | Frames lesen; Antwort enthält Base64 |
| POST | `/v1/gpio/configure` | BCM-Ausgänge anfordern |
| POST | `/v1/gpio/write` | Logische Pegel setzen |
| POST | `/v1/gpio/close` | GPIO-Handle freigeben |

## Fehlersuche

- **Bridge-App startet nicht:** I2C-Gerät oder GPIO-Gerät wurde im Dropdown nicht
  gefunden. Prüfe `dtparam=i2c_arm=on`, das `i2c-dev`-Modul und die
  Geräteauswahl.
- **Integration findet die Bridge nicht:** Bridge-App neu starten; die
  automatische Erkennung wird beim Start erneut gesendet. Alternativ die
  URL manuell eintragen.
- **PN532 antwortet nicht:** Adresse prüfen (`0x24` = 36), Verkabelung und
  DIP-Schalter kontrollieren.
- **GPIO-Feedback funktioniert nicht:** GPIO-Chip auswählen; auf dem Pi 5
  meist `4`. Die Pins müssen BCM-Pins sein.

## English summary

This Home Assistant OS bridge app exposes the PN532 I2C bus and Raspberry Pi GPIO
outputs to the **NFC Reader (I2C)** integration over the internal Supervisor
network. It does not parse tags or run automations; those stay in the
integration. Install it from **Settings → Apps**, select the I2C and GPIO devices,
then confirm the discovered bridge in the integration. No host ports are
published and no authentication is used; keep it on the internal network.
