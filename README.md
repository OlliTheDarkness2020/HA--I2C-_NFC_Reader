<p align="center">
  <img src="assets/icon.svg" width="104" height="104" alt="NFC Reader (I2C)">
</p>

<h1 align="center">NFC Reader (I2C)</h1>

<p align="center">
  <strong>PN532 NFC reader over I2C for Home Assistant</strong><br>
  Scan tags, read and write NDEF, and trigger local automations — no cloud required.
</p>

<p align="center">
  <a href="https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader"><img src="https://img.shields.io/badge/Home%20Assistant-2026.11%2B-41BDF5?logo=homeassistant&logoColor=white&style=flat-square" alt="Home Assistant 2026.11+"></a>
  <a href="#installation"><img src="https://img.shields.io/badge/Marketplace-Custom%20repository-41BDF5?logo=homeassistant&logoColor=white&style=flat-square" alt="Marketplace custom repository"></a>
  <a href="https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader/releases/latest"><img src="https://img.shields.io/github/v/release/OlliTheDarkness2020/HA--I2C-_NFC_Reader?style=flat-square" alt="Latest release"></a>
  <a href="https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader/actions/workflows/ci.yml"><img src="https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="#haos-app-bridge"><img src="https://img.shields.io/badge/HAOS-App-18BC9C?style=flat-square" alt="HAOS app"></a>
</p>

<p align="center">
  <a href="#deutsch">Deutsch</a> · <a href="#english">English</a> · <a href="docs/wiki/README.md">Wiki</a> · <a href="https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader/issues">Issues</a>
</p>

---

> [!NOTE]
> **Terminologie / Terminology:** Home Assistant nennt Add-ons seit Version 2026.2 **Apps**; der frühere Add-on Store ist der **App Store**. Technische Bezeichner wie der Slug `nfc_reader_i2c_bridge`, die Supervisor-API und `hassio_api` bleiben unverändert. / Home Assistant calls add-ons **apps** since 2026.2; the former Add-on Store is the **App Store**. Internal identifiers such as the slug, Supervisor API, and `hassio_api` stay unchanged.

## Deutsch

### Inhalt

| Bereich | Abschnitte |
|---|---|
| **Einstieg** | [Überblick](#überblick) · [Schnellstart](#schnellstart) · [Funktionen](#funktionen) |
| **Vorbereitung** | [Voraussetzungen](#voraussetzungen) · [Betriebsarten](#betriebsarten) · [Hardware](#hardware) |
| **Loslegen** | [Installation](#installation) · [Einrichtung](#einrichtung) · [Optionen](#optionen) |
| **Bedienung** | [Tag-Zuordnungen](#tag-zuordnungen) · [Entitäten, Events und Dienste](#entitäten-events-und-dienste) · [Automatisierungsbeispiele](#automatisierungsbeispiele) |
| **Referenz** | [NDEF-Unterstützung](#ndef-unterstützung) · [Fehlerbehebung](#fehlerbehebung) · [Diagnose](#diagnose) · [Entwicklung und Tests](#entwicklung-und-tests) · [Projektstruktur](#projektstruktur--project-structure) |

### Überblick

Diese Custom Integration verbindet einen lokal per I2C angeschlossenen **PN532**-NFC-Leser mit Home Assistant. Sie pollt im Hintergrund, liest optional NDEF-Inhalte, kann NDEF per Dienst schreiben und führt eine konfigurierbare Aktion aus. Einstellungen und Tag-Zuordnungen werden vollständig in der Home-Assistant-Oberfläche gepflegt.

Das Repository enthält zwei Komponenten:

| Komponente | Aufgabe |
|---|---|
| `custom_components/nfc_reader_i2c` | Integration: PN532-Protokoll, NDEF, Entitäten, Zuordnungen und Feedback |
| `nfc_reader_i2c_bridge` | Optionale HAOS-Bridge-App (technisch Add-on): führt I2C-Transaktionen und Pi-GPIO aus |

Die Integration unterstützt **direktes I2C** (Supervised/Container) und die **HAOS-App-Bridge**.

> [!TIP]
> Unter Home Assistant OS ist die Bridge der empfohlene Weg: Die Bridge-App erhält Zugriff auf I2C und GPIO, ohne den Core-Container privilegiert zu ändern.

### Schnellstart

1. PN532 auf **I2C** stellen (`SEL0=1`, `SEL1=0`) und mit **3,3 V** verkabeln.
2. I2C aktivieren; `sudo i2cdetect -y 1` muss den Leser unter `24` zeigen.
3. Unter **Home Assistant OS** die Bridge-App installieren. Bei Supervised/Container muss der Core-Container `/dev/i2c-1` sehen.
4. Integration über den Marketplace installieren, Einrichtung starten und eine Tag-Zuordnung anlegen.

### Funktionen

- **PN532 über I2C** – Bus und Adresse in der GUI konfigurierbar.
- **Zwei Betriebsarten** – direkte I2C-Verbindung oder HAOS-Bridge für I2C und Pi-GPIO.
- **Automatisches Polling** auf passive ISO-14443-A-Tags.
- **Tag-Zuordnungen** – UID auswählen oder eingeben und beliebige Home-Assistant-Aktionen hinterlegen.
- **NDEF-Filter** – Zuordnung optional nur bei passendem Text oder URI auslösen.
- **NDEF-Lesen** für NFC Forum Type 2 (NTAG, Mifare Ultralight): Text-, URI- und MIME-Text-Records.
- **NDEF-Schreiben** per Dienst: Text oder URI auf einen passenden Type-2-Tag schreiben, mit UID-Prüfung, Testlauf und Read-back-Verifikation.
- **Debug-Modus** – Chip- und NDEF-Daten anzeigen, ohne Zuordnungen, Events oder Feedback auszuführen.
- **Entitäten** für letzten Tag, Verbindung und Scan-Events.
- **Optionales Feedback** über PN532-GPIO oder Raspberry-Pi-GPIO, mit bis zu drei LEDs und frei wählbarer Bedeutung (OK, Unbekannter Tag, Fehler, Störung).
- **Live-Optionen** ohne Neustart oder Reload.
- **Diagnose-Download** für die Fehlersuche.

### Voraussetzungen

| Komponente | Anforderung |
|---|---|
| Home Assistant | 2026.11 oder neuer |
| Hardware | Raspberry Pi 4 oder 5 mit PN532-Modul im I2C-Modus |
| I2C | aktiviert; Leser unter `0x24` (dezimal 36) sichtbar |
| Integration | Marketplace (öffentliches Repository) oder manuelle Installation |
| HAOS | optionale Bridge-App `nfc_reader_i2c_bridge` |
| Supervised/Container | Zugriff auf `/dev/i2c-1`; für Pi-Feedback zusätzlich auf `/dev/gpiochipN` |
| Python | wird von Home Assistant bereitgestellt (>= 3.14) |

Die Integration benötigt nur `smbus2==0.6.1` als zusätzliche Python-Abhängigkeit. Home Assistant installiert sie beim Einrichten automatisch.

### Betriebsarten

| Modus | Typische Installation | Zugriff auf I2C |
|---|---|---|
| **Direct I2C** | Supervised oder Container | Der Core-Container öffnet `/dev/i2c-1` selbst. |
| **HAOS-App-Bridge** | Home Assistant OS | Die Bridge-App öffnet `/dev/i2c-1` und `/dev/gpiochipN`. |

#### Direct I2C

Home Assistant öffnet den Bus selbst. Das passt zu **Home Assistant Supervised** oder einem Container, in dem das I2C-Gerät eingebunden ist. Bus und Adresse werden bei der Einrichtung eingegeben.

#### HAOS-App-Bridge

Unter **Home Assistant OS** kann der Core-Container das I2C-Gerät normalerweise nicht selbst öffnen. Die Bridge-App **NFC Reader (I2C) Bridge** läuft als Container mit Zugriff auf `/dev/i2c-1` und `/dev/gpiochipN` und stellt eine lokale HTTP-API im Supervisor-Netzwerk bereit.

Die Integration spricht weiterhin das PN532-Protokoll; die Bridge-App führt nur die I2C-Transaktionen und GPIO-Schreibvorgänge aus.

> [!IMPORTANT]
> Die Bridge-App veröffentlicht **keinen Port ins LAN** und verwendet keine Authentifizierung. Sie ist nur über das interne Supervisor-Netzwerk erreichbar und sollte nicht mit `host_network` oder zusätzlichen Portfreigaben betrieben werden.

Ein Leser pro Bus/Adresse bzw. pro Bridge-URL wird unterstützt. Die Installationsschritte stehen unter **Installation → Bridge-App für HAOS**.

### Hardware

<p align="center">
  <img src="assets/pn532-nfc-rfid-v3-modul.jpg" alt="PN532 NFC RFID Modul V3" width="480">
</p>

*PN532 NFC RFID Modul V3*

#### Technische Daten

| Eigenschaft | Wert |
|---|---|
| Chip | NXP PN532 (80C51-Kern) |
| Frequenz | 13,56 MHz |
| Schnittstellen | I2C, SPI, HSU (umschaltbar) |
| I2C-Adresse | `0x24` (7 Bit) |
| Versorgungsspannung | 3,3–5 V DC |
| Logikpegel | 3,3 V; Board mit Level-Shifter, Modulvariante prüfen |
| Antenne | integrierte PCB-Antenne |
| Reichweite | ca. 5–7 cm (tag- und antennenabhängig) |
| Unterstützte Standards | ISO/IEC 14443 A/B, FeliCa, NFCIP-1 |
| Abmessungen (L × B × H) | ca. **42,7 × 40,4 × 4,0 mm** (Platine ohne Stiftleisten) |
| Bauhöhe mit Stiftleisten | bestückungsabhängig, größer als 4 mm |
| Besonderheiten | zwei Montagebohrungen, Modusschalter |

Die Abmessungen stammen aus dem [Elechouse PN532 V3 User Guide](https://www.elechouse.com/elechouse/images/product/PN532_module_V3/PN532_%20Manual_V3.pdf).

#### PN532 auf I2C stellen

Der PN532 muss in den **I2C-Modus** gebracht werden. Bei den üblichen roten/gelben Modul-Boards geschieht das über die DIP-Schalter:

| Schalter | Stellung für I2C |
|---|---|
| `SEL0` | `1` (ON) |
| `SEL1` | `0` (OFF) |

Manche Boards beschriften den Modus direkt mit `I2C`. Prüfe im Zweifel die Beschriftung auf der Platine.

#### Verkabelung am Raspberry Pi

Die Belegung gilt für den 40-Pin-Header des Raspberry Pi 4 und 5:

| PN532 | Raspberry Pi | Physischer Pin |
|---|---|---|
| `VCC` | `3V3` | 1 |
| `GND` | `GND` | 6 |
| `SDA` | `GPIO2 (SDA)` | 3 |
| `SCL` | `GPIO3 (SCL)` | 5 |

> [!WARNING]
> Den PN532 mit **3,3 V** versorgen. Nicht 5 V an die Logikpins anlegen. Einige Module haben einen Spannungsregler und vertragen 5 V am VCC-Pin; die Logikpegel bleiben trotzdem 3,3 V. Im Zweifel das Datenblatt des konkreten Moduls prüfen. Eine gemeinsame Masse ist erforderlich.

#### I2C aktivieren

##### Home Assistant OS

Auf der Boot-Partition des Raspberry Pi in `config.txt` eintragen:

```ini
# config.txt
dtparam=i2c_arm=on
```

Zusätzlich das Modul `i2c-dev` laden, entweder über `CONFIG/modules/i2c-dev` auf der Boot-Partition oder über `/etc/modules-load.d/i2c-dev.conf`. Danach neu starten. Die Bridge-App muss `/dev/i2c-1` im Geräte-Dropdown anbieten.

##### Raspberry Pi OS / Supervised

```bash
sudo raspi-config
# Interface Options → I2C → Yes
sudo reboot
```

Alternativ in `/boot/firmware/config.txt` (ältere Systeme: `/boot/config.txt`):

```ini
dtparam=i2c_arm=on
```

Nach dem Neustart prüfen:

```bash
sudo i2cdetect -y 1
```

Der PN532 erscheint als `24`. Ist die Adresse nicht sichtbar, stimmen Verkabelung, Versorgung, DIP-Schalter oder I2C-Aktivierung nicht.

#### Zugriff aus dem Home-Assistant-Container

Home Assistant Supervised läuft privilegiert und bindet `/dev` normalerweise in den Container ein. Prüfe den Zugriff mit:

```bash
docker exec homeassistant python3 -c "import os; os.open('/dev/i2c-1', os.O_RDWR)"
```

Keine Ausgabe und Rückgabewert 0 bedeuten: Der Container kann den Bus öffnen. Bei `Permission denied` muss der Containerzugriff angepasst werden, zum Beispiel über `--device=/dev/i2c-1` oder privilegierten Betrieb. Das ist eine Änderung an der Container-Konfiguration, nicht an dieser Integration. Unter Home Assistant OS ist stattdessen der Bridge-Modus vorgesehen.

#### Feedback anschließen (optional)

Die Rückmeldung kann über zwei GPIO-Controller erfolgen:

| Controller | Pins | Zugriff |
|---|---|---|
| PN532 | `P32` oder `P34` (P3-Port) | über den bestehenden I2C-Bus |
| Raspberry Pi | BCM `GPIO4`–`GPIO27` (ohne 14/15) | `/dev/gpiochipN` (Standard 0) im Core-Container |

Beispiele für den Raspberry Pi: BCM17 = physischer Pin 11, BCM27 = physischer Pin 13, GND = Pin 9. Buzzer oder LED nie direkt mit voller Last an einen GPIO-Pin hängen, sondern über einen Transistor/Treiber versorgen; die GPIOs liefern nur 3,3 V und wenige Milliampere. Gemeinsame Masse nicht vergessen.

Die Raspberry-Pi-Variante nutzt die Linux-GPIO-Zeichengeräte direkt, ohne zusätzliche Python-Abhängigkeit. Der Core-Container muss das Gerät sehen:

```bash
ls -l /dev/gpiochip*
docker exec homeassistant ls -l /dev/gpiochip*
```

Bei Home Assistant Supervised ist `/dev` normalerweise eingebunden. Fehlt `/dev/gpiochip0` im Container, muss der Containerzugriff angepasst werden; das ist keine Einstellung dieser Integration.

Im Bridge-Betrieb wählt die Bridge-App den GPIO-Chip; die Option **Raspberry-Pi-GPIO-Chip** wird dann ignoriert. Die Pins bleiben BCM-Pins (`GPIO4`–`GPIO27`, ohne 14/15). Für aktive-low-Hardware die Option **Active-Low-Ausgänge** aktivieren.

### Installation

> [!WARNING]
> **Breaking Change in 0.4.0:** Die interne Domain heißt jetzt `nfc_reader_i2c`; die Bridge-App verwendet den Slug `nfc_reader_i2c_bridge` und den Hostnamen `nfc-reader-i2c-bridge`. Bestehende Integrationseinträge und die bisherige Bridge-App werden nicht automatisch übernommen. Tag-Zuordnungen vorher notieren, alten Integrationseintrag und alte Bridge-App entfernen, dann beide neu installieren und einrichten. Dienst, Events und Entity-IDs verwenden jetzt `nfc_reader_i2c...`.

#### Integration über den Marketplace (empfohlen)

Seit Home Assistant 2026.11 ist der frühere HACS als **Marketplace** fest in Home Assistant integriert. Custom-Repositories müssen öffentlich sein; für das Hinzufügen ist eine GitHub-Verbindung erforderlich.

1. **Einstellungen → Marketplace** öffnen.
2. Oben rechts **Über Link hinzufügen** wählen.
3. `https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader` als GitHub-Link eintragen und **Hinzufügen** wählen.
4. Falls der Typ nicht erkannt wird, unter **Typ** **Integration** auswählen und erneut **Hinzufügen** wählen.
5. Das Repository öffnen und **Installieren** wählen. Die Einrichtung startet normalerweise direkt; sonst **Einstellungen → Geräte & Dienste → Integration hinzufügen**.
6. Falls die Integration nicht sofort erscheint, Home Assistant neu starten.

> [!NOTE]
> Die Datei `hacs.json` behält ihren Namen. Der Marketplace nutzt weiterhin genau diese Metadatendatei.

Der Marketplace installiert **nur die Integration**, keine Apps. Für HAOS die Bridge-App zusätzlich über den **App Store** installieren.

#### Integration manuell

1. Den Ordner `custom_components/nfc_reader_i2c` nach `/config/custom_components/nfc_reader_i2c` kopieren.
2. Home Assistant neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **NFC Reader (I2C)** suchen.

Nach dem Neustart installiert Home Assistant `smbus2==0.6.1` automatisch.

#### Bridge-App für HAOS

Vor der Einrichtung unter Home Assistant OS installieren:

1. **Einstellungen → Apps → App installieren** öffnen.
2. Drei-Punkte-Menü → **Repositories** → `https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader` hinzufügen.
3. **NFC Reader (I2C) Bridge** installieren und starten.
4. Unter **Konfiguration** das I2C-Gerät (`/dev/i2c-1`), die Adresse (`36`) und das GPIO-Gerät (`/dev/gpiochip0`; Pi 5 oft `/dev/gpiochip4`) wählen.
5. Die Integration erkennt die Bridge-App normalerweise automatisch. Andernfalls in der Integration **HAOS-App-Bridge** wählen und die App-URL eintragen, z. B. `http://nfc-reader-i2c-bridge:8765`.

Die Bridge-App veröffentlicht keinen Port ins LAN und verwendet keine Authentifizierung. Details und die API stehen in `nfc_reader_i2c_bridge/README.md`.

### Einrichtung

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen**.
2. **NFC Reader (I2C)** auswählen.
3. **Verbindungsart** wählen: **Direct I2C** oder **HAOS-App-Bridge**.
4. Bei direktem I2C Bus und Adresse eingeben; bei der Bridge die URL bestätigen oder eingeben.

| Feld | Standard | Bedeutung |
|---|---|---|
| Verbindungsart | `Direct I2C` | Direkt aus dem Core-Container oder über die HAOS-Bridge-App |
| I2C-Bus | `1` | Busnummer; auf dem Raspberry Pi meist 1 |
| I2C-Adresse | `36` | 7-Bit-Adresse in Dezimalform; `0x24` = 36 |
| Bridge-URL | – | z. B. `http://nfc-reader-i2c-bridge:8765`; ohne Pfad und Query |

Die Integration öffnet die Verbindung und liest die Firmware-Version des PN532. Erst bei erfolgreicher Antwort wird der Eintrag angelegt.

| Fehler | Ursache |
|---|---|
| `bus_not_found` | `/dev/i2c-1` existiert nicht; I2C ist nicht aktiviert |
| `permission_denied` | Der Container darf das I2C-Gerät nicht öffnen |
| `cannot_connect` | Keine Antwort vom PN532; Verkabelung, Strom, Adresse oder DIP-Schalter prüfen |
| `bridge_cannot_connect` | Bridge-App nicht erreichbar oder PN532 antwortet über die Bridge nicht |
| `invalid_bridge_url` | URL ungültig; nur `http://host:port` ohne Pfad verwenden |

Es wird genau ein Leser pro Bus/Adresse bzw. pro Bridge-URL unterstützt. Ein zweiter Eintrag mit derselben Kombination wird abgelehnt.

### Optionen

Die Optionen sind unter **Einstellungen → Geräte & Dienste → NFC Reader (I2C) → Konfigurieren** erreichbar. Änderungen werden sofort angewendet; ein Neustart ist nicht nötig.

| Option | Standard | Beschreibung |
|---|---|---|
| Debug-Modus | aus | Zeigt Chip- und NDEF-Daten, führt aber keine Zuordnungen, Events oder Rückmeldungen aus |
| NDEF-Inhalte lesen | an | Liest NDEF-Nachrichten von Type-2-Tags |
| Entprellzeit | `2,0 s` | Mindestabstand, bevor derselbe Tag erneut auslöst (0–30 s) |
| Rückmeldung aktivieren | aus | Buzzer/LED über den gewählten GPIO-Controller ansteuern |
| GPIO-Controller | `PN532` | `PN532` (P32/P34) oder `Raspberry Pi` (BCM-GPIO; direkt oder über die Bridge) |
| Buzzer-Pin | `none` | `P32`/`P34` für PN532 oder `GPIO4`–`GPIO27` für Raspberry Pi |
| LED-Pin | `none` | `P32`/`P34` für PN532 oder `GPIO4`–`GPIO27` für Raspberry Pi |
| LED 2 – Pin | `none` | Optional: Raspberry-Pi-GPIO `GPIO4`–`GPIO27` |
| LED 2 – Bedeutung | – | Wird im zweiten Schritt abgefragt, sobald ein Pin gewählt ist; `OK`, `Unbekannter Tag`, `Fehler` oder `Störung` |
| LED 3 – Pin | `none` | Optional: Raspberry-Pi-GPIO `GPIO4`–`GPIO27` |
| LED 3 – Bedeutung | – | Wird im zweiten Schritt abgefragt, sobald ein Pin gewählt ist; `OK`, `Unbekannter Tag`, `Fehler` oder `Störung` |
| Raspberry-Pi-GPIO-Chip | `0` | `/dev/gpiochipN` für direkte Nutzung; Pi 4 = 0, Pi 5 ggf. 4. Bei der Bridge wählt die Bridge-App den Chip. |
| Active-Low-Ausgänge | aus | Logik invertieren, wenn Buzzer/LED bei LOW aktiv sind |
| Pulse bei Erfolg | `1` | Anzahl der Pulse nach einer ausgeführten Zuordnung (0–5) |
| Pulse bei unbekanntem Tag | `2` | Anzahl der Pulse, wenn keine Zuordnung passt (0–5) |
| Pulse bei Fehler | `3` | Anzahl der Pulse, wenn eine Aktion fehlschlägt (0–5) |
| Pulsdauer | `80 ms` | Länge eines Pulses (20–1000 ms) |
| Pause zwischen Pulsen | `80 ms` | Pause zwischen Pulsen (20–1000 ms) |

#### Zweite und dritte LED

LED 2 und LED 3 sind optional. Sie hängen immer an Raspberry-Pi-GPIOs (direkt oder über die Bridge), auch wenn Buzzer und LED 1 die PN532-Pins P32/P34 nutzen. So zeigt die Störungs-LED den Zustand des Lesers auch dann an, wenn der PN532 selbst nicht antwortet.

| Bedeutung | Verhalten |
|---|---|
| OK | Pulsmuster nach einer ausgeführten Zuordnung |
| Unbekannter Tag | Pulsmuster, wenn keine Zuordnung passt |
| Fehler | Pulsmuster, wenn eine Aktion fehlschlägt |
| Störung | Dauerlicht, solange der Leser nicht erreichbar ist; aus nach der Wiederverbindung |

Die Bedeutung wird erst auf der zweiten Seite der Optionen abgefragt, und nur für LEDs, deren Pin nicht `none` ist. Für eine neue LED ist `OK` vorausgewählt.

Pulsanzahl, Pulsdauer und Pause gelten wie bei Buzzer und LED 1. Die Störungs-LED bleibt auch im Debug-Modus aktiv, weil sie den Hardwarezustand anzeigt.

#### Debug-Modus

Der Debug-Modus ist zum Erlernen und Prüfen neuer Tags gedacht:

- Der Leser pollt weiter und liest NDEF-Daten.
- Der Sensor **Letzter Tag** wird aktualisiert; zusätzlich erscheinen `uid_bytes`, `ndef_raw` und `debug` als Attribute.
- Es werden **keine** Zuordnungen ausgeführt.
- Es werden **keine** Bus-Events und **keine** Event-Entitäten ausgelöst.
- Es wird **keine** Rückmeldung (Buzzer/LED) gegeben.
- Es werden **keine** Tags im Home-Assistant-Tag-Register angelegt.

Ablauf zum Anlegen einer Zuordnung:

1. Debug-Modus einschalten.
2. Tag auflegen und UID aus dem Sensor oder aus **Einstellungen → System → Protokolle** ablesen.
3. Debug-Modus ausschalten.
4. **Tag-Zuordnung hinzufügen** und die UID auswählen/eingeben.

### Tag-Zuordnungen

Zuordnungen sind **Config Subentries** des Integrationseintrags. Auf der Geräte-/Integrationsseite:

1. **Tag-Zuordnung hinzufügen** wählen.
2. Tag-UID aus den zuletzt gesehenen Tags auswählen oder manuell eingeben.
3. Aktionen über den Home-Assistant-Aktionsselektor hinterlegen.
4. Optional einen NDEF-Filter setzen.
5. **Aktiv** lassen und speichern.

| Feld | Bedeutung |
|---|---|
| Tag-UID | 8, 14 oder 20 Hex-Zeichen (4, 7 oder 10 Byte), optional mit `:` oder `-` getrennt |
| Aktionen | Eine oder mehrere Home-Assistant-Aktionen, z. B. `light.turn_on` |
| NDEF-Filter | Optional; Groß-/Kleinschreibung wird ignoriert; sucht im NDEF-Text und in der NDEF-URI |
| Aktiv | Deaktivierte Zuordnungen bleiben erhalten, lösen aber nicht aus |

Die UID wird normalisiert gespeichert (Großbuchstaben, ohne Trennzeichen) und kann nachträglich **nicht** geändert werden. Für einen anderen Tag eine neue Zuordnung anlegen. Doppelte UIDs werden abgelehnt.

Bei einem Scan wird die erste **aktive** Zuordnung verwendet, deren UID passt und deren NDEF-Filter – falls gesetzt – zutrifft. Ohne Filter genügt die UID. Ist NDEF-Lesen deaktiviert oder liefert der Tag keine NDEF-Daten, passen nur Zuordnungen ohne NDEF-Filter.

### Entitäten, Events und Dienste

Nach der Einrichtung entstehen diese Entitäten (Namen können je nach Gerätenamen abweichen):

| Entität | Typ | Bedeutung |
|---|---|---|
| `sensor.nfc_reader_i2c_letzter_tag` | Sensor | UID des zuletzt erkannten Tags als Zustand |
| `binary_sensor.nfc_reader_i2c_leser` | Binärsensor | Verbindung zum PN532 |
| `event.nfc_reader_i2c_tag_scan` | Event | `scanned` oder `unknown_tag` (nur außerhalb des Debug-Modus) |
| `button.nfc_reader_i2c_signal_testen` | Button | Spielt das Erfolgsmuster zur Kontrolle ab |

#### Attribute des Sensors „Letzter Tag“

| Attribut | Inhalt |
|---|---|
| `tag_id` | UID mit Doppelpunkten, z. B. `04:A2:B3:C4` |
| `tag_type` | Erkannter Tag-Typ, z. B. `Mifare Ultralight / NTAG` |
| `atqa` | ATQA als Hex-String |
| `sak` | SAK als Hex-String |
| `scanned_at` | Zeitstempel des Scans (ISO 8601) |
| `mapping` | Titel der verwendeten Zuordnung oder `null` |
| `ndef_text` | Erster erkannter NDEF-Text |
| `ndef_uri` | Erste erkannte NDEF-URI |
| `ndef_size` | Größe der NDEF-Nachricht in Byte |
| `ndef_error` | Fehler beim NDEF-Lesen oder `null` |
| `ndef_records` | Liste der Records mit Typ, Text, URI, Sprache, MIME und Payload-Hex |
| `debug` | Nur im Debug-Modus: `true` |
| `uid_bytes` | Nur im Debug-Modus: UID als Hex ohne Trennzeichen |
| `ndef_raw` | Nur im Debug-Modus: rohe NDEF-Nachricht als Hex |

#### Bus-Events

Außerhalb des Debug-Modus werden Home-Assistant-Bus-Events ausgelöst:

| Event | Wann |
|---|---|
| `nfc_reader_i2c_tag_scanned` | Eine Zuordnung wurde gefunden; die Aktion wird ausgeführt |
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
  "ndef_records": [
    {
      "tnf": 1,
      "type": "T",
      "text": "Hallo",
      "uri": null,
      "language": "de",
      "mime": null,
      "payload_hex": "02646548616C6C6F"
    }
  ],
  "ndef_error": null,
  "mapped": true,
  "mapping": "04:A2:B3:C4"
}
```

#### Dienst `nfc_reader_i2c.beep`

```yaml
action: nfc_reader_i2c.beep
data:
  pattern: success   # success | unknown | error
```

Der Dienst spielt das gewählte Muster auf allen eingerichteten Lesern. Ohne aktivierte Rückmeldung oder ohne konfigurierte Pins ist er ein No-op. Der Button **Signal testen** verwendet `success`.

#### Dienst `nfc_reader_i2c.write_tag`

Schreibt **einen** Text- oder URI-Record auf einen **NFC Forum Type-2-Tag** (NTAG213/215/216, Mifare Ultralight). Der Tag muss während des gesamten Vorgangs am Leser liegen. Die Ziel-UID ist Pflicht: Ein anderer Tag wird niemals beschrieben.

```yaml
action: nfc_reader_i2c.write_tag
data:
  tag_id: "04:A2:B3:C4"   # UID des Ziel-Tags, mit oder ohne Doppelpunkte
  text: "Hallo"            # genau eines von text oder uri
  language: de             # BCP-47, Standard en
  timeout: 20              # 5–60 Sekunden
response_variable: write_result
```

Für eine URI statt Text `uri: "https://example.com"` verwenden. Ein **Testlauf** prüft Tag und Nutzlast, ohne zu schreiben:

```yaml
action: nfc_reader_i2c.write_tag
data:
  tag_id: "04A2B3C4"
  uri: "https://example.com/tuer"
  dry_run: true
```

Nur Home-Assistant-Administratoren dürfen den Dienst aufrufen. Die Antwort enthält `tag_id`, `capacity`, `bytes`, `padded_bytes`, `pages`, `dry_run` und `verified`. Nach dem Schreiben wird der NDEF-TLV byteweise zurückgelesen; erst dann ist `verified: true`. Der Dienst schreibt **nur den NDEF-Bereich ab Seite 4** und fasst UID-, Capability-Container-, Lock- und OTP-Seiten nicht an. Vorhandene NDEF-Daten werden ersetzt; weitere TLVs vor der NDEF-Nachricht werden nur mit `force: true` überschrieben.

> [!WARNING]
> Schreiben ist ein destruktiver Vorgang. Nutze zuerst `dry_run: true`, halte den Tag ruhig am Leser und verwende `force` nur nach einer Sicherung. Bei einem Abbruch kann der Tag teilweise beschrieben sein; die Fehlermeldung nennt die bereits geschriebenen Seiten. Der Dienst wiederholt Schreibvorgänge nicht automatisch.

#### Variablen in Zuordnungs-Aktionen

Die Aktionen einer Zuordnung erhalten dieselben Werte wie das Bus-Event, unter anderem:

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

### Automatisierungsbeispiele

#### Auf das Event der Event-Entität reagieren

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

#### Auf das Bus-Event reagieren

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

Wenn die Zuordnung bereits eine Aktion ausführt, nicht dieselbe Aktion zusätzlich über ein Bus-Event auslösen – sonst läuft sie doppelt.

### NDEF-Unterstützung

Unterstützt werden **NFC Forum Type 2**-Tags, insbesondere NTAG213/215/216 und Mifare Ultralight. Gelesen werden:

- **Text-Records** (UTF-8 und UTF-16, mit Sprachcode)
- **URI-Records** (alle NFC-Forum-Präfixe)
- **MIME-Records** vom Typ `text/*`
- Mehrere Records pro Nachricht; der erste Text und die erste URI werden zusätzlich als `ndef_text`/`ndef_uri` bereitgestellt

Geschrieben werden kann **ein** Text- oder URI-Record pro Aufruf. Nicht unterstützt:

- Mifare Classic (NDEF kann ohne Schlüssel nicht gelesen oder geschrieben werden)
- NFC Forum Type 4 / DESFire / JavaCard
- verschachtelte oder gechunkte NDEF-Nachrichten
- MIME-, mehrere oder gechunkte Records beim Schreiben
- gleichzeitiges Beschreiben mehrerer Tags

Grenzen: maximal 1008 Byte NDEF-Daten, 2 Sekunden Lese-Timeout pro Tag, 20 Sekunden Standard-Wartezeit beim Schreiben (5–60 Sekunden konfigurierbar). NDEF-Fehler blockieren den Scan nicht; sie erscheinen in `ndef_error`.

#### NDEF schreiben

Der Dienst `nfc_reader_i2c.write_tag` schreibt Text oder URI auf einen Type-2-Tag. Details, Beispiele und Sicherheitshinweise stehen unter [Dienst `nfc_reader_i2c.write_tag`](#dienst-nfc_reader_i2cwrite_tag). Für ein Dashboard eignet sich ein Skript mit Variablen, damit die Ziel-UID nicht fest im Button steht:

```yaml
# script.nfc_tag_beschreiben
sequence:
  - action: nfc_reader_i2c.write_tag
    data:
      tag_id: "{{ tag_id }}"
      text: "{{ text }}"
      language: de
      dry_run: "{{ dry_run | default(false) | bool }}"
    response_variable: result
  - action: notify.persistent_notification
    data:
      title: NFC-Tag
      message: "{{ result.tag_id }}: {{ result.pages }} Seite(n), verified={{ result.verified }}"
```

Mögliche Werte für `ndef_error`:

`unsupported_tag_type`, `no_ndef`, `invalid_cc`, `unsupported_cc_version`, `read_protected`, `cc_truncated`, `tlv_truncated`, `record_truncated`, `chunked_not_supported`, `uri_prefix_invalid`, `text_truncated`, `uri_truncated`, `timeout`, `read_error`

### Fehlerbehebung

#### Kein I2C-Bus gefunden

- `ls /dev/i2c-*` im Container prüfen.
- I2C am Raspberry Pi aktivieren und neu starten.
- Bei Home Assistant OS ist `/dev/i2c-1` im Core-Container oft nicht verfügbar; dafür den Bridge-Modus verwenden.

#### `permission_denied`

- Der Container muss `/dev/i2c-1` öffnen dürfen.
- Unter Supervised den Container privilegiert betreiben oder das Gerät explizit durchreichen.
- Test: `docker exec homeassistant python3 -c "import os; os.open('/dev/i2c-1', os.O_RDWR)"`.

#### `cannot_connect` / Leser offline

- PN532 mit 3,3 V versorgen; GND gemeinsam. 5 V nur an VCC, niemals an SDA/SCL.
- SDA/SCL nicht vertauscht; Pull-ups vorhanden (viele Module haben sie). Bei langen Leitungen und Fehlern zusätzlich 4,7–10 kΩ nach 3,3 V prüfen.
- Modusschalter auf I2C stellen (V3: SEL0=1, SEL1=0; Beschriftung auf der Platine prüfen).
- `sudo i2cdetect -y 1` muss `24` zeigen.
- Adresse in der Integration muss `36` (dezimal) sein. `24` wäre `0x18` und ist nicht die PN532-Adresse.
- Nach drei Fehlversuchen meldet der Binärsensor „offline“; die Integration versucht automatisch weiter und verbindet sich nach Erfolg wieder.

#### `Pn532TimeoutError` / PN532 wird nicht bereit

- `sudo i2ctransfer -y 1 r1@0x24` lesen: `0x01` bedeutet bereit, `0x00` bedeutet beschäftigt oder keine Antwort. Wiederholt `0x00` → Stromversorgung, Modusschalter und Reset prüfen; die Adresse allein sagt noch nicht, dass der PN532 Befehle annimmt.
- ACK-Test (danach den PN532 kurz stromlos machen, weil die Firmware-Antwort noch aussteht):
  ```bash
  sudo i2ctransfer -y 1 w9@0x24 0x00 0x00 0xff 0x02 0xfe 0xd4 0x02 0x2a 0x00
  sleep 0.1
  sudo i2ctransfer -y 1 r7@0x24
  ```
  Erwartet: `0x01 0x00 0x00 0xff 0x00 0xff 0x00`. Kommt stattdessen `0x00 ...` oder ein I2C-Fehler, liegt es nicht an der Frame-Auswertung der Integration.
- `dmesg | grep -i i2c` auf `clock stretch timeout`, `NAK` oder `error` prüfen.
- Bei der Bridge zusätzlich das Protokoll der Bridge-App und `/health` prüfen.

#### NDEF wird nicht angezeigt

- Der Tag muss ein Type-2-Tag sein (NTAG/Ultralight), kein Mifare Classic oder DESFire.
- Der Tag muss NDEF-formatiert sein und einen NDEF-TLV enthalten.
- Debug-Modus einschalten und `ndef_error` sowie `ndef_raw` prüfen.
- Bei `read_protected` oder `timeout` kann ein anderer Tag oder ein erneutes Auflegen helfen.

#### Rückmeldung funktioniert nicht

- Rückmeldung aktivieren, den passenden **GPIO-Controller** wählen und mindestens einen Pin (Buzzer oder LED) auswählen.
- Bei PN532: `P32`/`P34` wählen; P32 wird auf manchen Boards für REQ/Wakeup genutzt, dann P34 verwenden.
- Bei Raspberry Pi: BCM-Pin `GPIO4`–`GPIO27` wählen und prüfen, ob `/dev/gpiochip0` im Core-Container sichtbar ist.
- Active-Low passend zur Hardware setzen.
- Button **Signal testen** oder Dienst `nfc_reader_i2c.beep` verwenden.
- Buzzer/LED über Transistor oder Treiber betreiben; die GPIOs sind schwach.

#### Derselbe Tag löst nur einmal aus

Das ist beabsichtigt: Solange der Tag auf dem Leser bleibt, wird er nicht erneut ausgelöst. Erst nach Entfernen und erneutem Auflegen – und nach Ablauf der Entprellzeit – startet er wieder. Für schnellere Wiederholungen die Entprellzeit reduzieren.

### Diagnose

**Einstellungen → Geräte & Dienste → NFC Reader (I2C) → Diagnose** lädt eine JSON-Datei mit:

- Eintragsdaten und Optionen
- Firmware-Rohdaten und Version
- Verbindungsstatus
- letzter Scan mit Tag-Typ, ATQA/SAK, NDEF-Größe und -Fehler
- letzte Zuordnung (redigiert)
- zuletzt gesehene UIDs (redigiert)
- Zuordnungen mit Aktivierungsstatus; UID, Titel, Aktionen und NDEF-Filter redigiert

Aktionen, Tag-UIDs, NDEF-Text, NDEF-URI, NDEF-Rohdaten und NDEF-Filter werden vor der Ausgabe durch `**REDACTED**` ersetzt. Eintragsdaten, Optionen, Firmware und Verbindungsstatus bleiben sichtbar.

### Entwicklung und Tests

Die Protokoll-, NDEF-, Tag-, Präsenz-, Feedback-, Options- und Mapping-Logik ist ohne Home Assistant testbar. Die Tests importieren die Integrationsmodule über einen Paket-Stub, damit `__init__.py` nicht Home Assistant benötigt.

```bash
python -m pip install -r requirements_test.txt
python -m pytest tests -q
python -m compileall -q custom_components
```

Getestet mit Python 3.15; die Integration selbst setzt die von Home Assistant 2026.11 bereitgestellte Python-Version voraus. Ein vollständiger Home-Assistant-Start und echte Hardwaretests sind nur auf dem Raspberry Pi möglich.

Die CI führt bei jedem Push und Pull Request Tests und Hassfest aus; die Marketplace-Validierung nutzt die offizielle `hacs/action`.

Die Projektstruktur steht am Ende dieser Datei.

[English version](#english)

---

## English

### Contents

| Section | Pages |
|---|---|
| **Start** | [Overview](#overview) · [Quick start](#quick-start) · [Features](#features) |
| **Prepare** | [Requirements](#requirements) · [Operating modes](#operating-modes) · [Hardware](#hardware-1) |
| **Install** | [Installation](#installation-1) · [Setup](#setup) · [Options](#options) |
| **Use** | [Tag mappings](#tag-mappings) · [Entities, events, and services](#entities-events-and-services) · [Automation examples](#automation-examples) |
| **Reference** | [NDEF support](#ndef-support) · [Troubleshooting](#troubleshooting) · [Diagnostics](#diagnostics) · [Development](#development) · [Project structure](#projektstruktur--project-structure) |

### Overview

This custom integration connects a locally attached **PN532** NFC reader over I2C to Home Assistant. It polls in the background, optionally reads NDEF content, can write NDEF through a service, and runs a configurable action. Settings and tag mappings are managed entirely in the Home Assistant UI.

The repository contains two components:

| Component | Purpose |
|---|---|
| `custom_components/nfc_reader_i2c` | Integration: PN532 protocol, NDEF, entities, mappings, and feedback |
| `nfc_reader_i2c_bridge` | Optional HAOS app: performs I2C transactions and Pi GPIO writes |

The integration supports **direct I2C** (Supervised/container) and the **HAOS app bridge**.

> [!TIP]
> On Home Assistant OS, the bridge is the recommended path: the bridge app gets I2C and GPIO access without changing the Core container privileges.

### Quick start

1. Set the PN532 to **I2C** (`SEL0=1`, `SEL1=0`) and wire it for **3.3 V**.
2. Enable I2C; `sudo i2cdetect -y 1` must show the reader at `24`.
3. On **Home Assistant OS**, install the bridge app. On Supervised/container, make `/dev/i2c-1` visible to the Core container.
4. Install the integration through the Marketplace, start setup, and add a tag mapping.

### Features

- **PN532 over I2C** – bus and address configurable in the UI.
- **Two modes** – direct I2C or the HAOS bridge for I2C and Pi GPIO.
- **Automatic polling** for passive ISO 14443-A tags.
- **Tag mappings** – select or enter a UID and attach arbitrary Home Assistant actions.
- **NDEF filter** – optionally trigger a mapping only when text or URI matches.
- **NDEF reading** for NFC Forum Type 2 (NTAG, Mifare Ultralight): text, URI, and MIME text records.
- **NDEF writing** via a service: write text or a URI to a matching Type 2 tag, with UID matching, dry run, and read-back verification.
- **Debug mode** – show chip and NDEF data without running mappings, events, or feedback.
- **Entities** for the last tag, connectivity, and scan events.
- **Optional feedback** through PN532 GPIO or Raspberry Pi GPIO, with up to three LEDs and selectable meanings (OK, unknown tag, error, fault).
- **Live options** without a restart or reload.
- **Diagnostics download** for troubleshooting.

### Requirements

| Component | Requirement |
|---|---|
| Home Assistant | 2026.11 or newer |
| Hardware | Raspberry Pi 4 or 5 with a PN532 module in I2C mode |
| I2C | enabled; reader visible at `0x24` (decimal 36) |
| Integration | Marketplace (public repository) or manual installation |
| HAOS | optional `nfc_reader_i2c_bridge` app |
| Supervised/container | access to `/dev/i2c-1`; for Pi feedback also `/dev/gpiochipN` |
| Python | provided by Home Assistant (>= 3.14) |

The integration adds only `smbus2==0.6.1` as a Python dependency. Home Assistant installs it automatically during setup.

### Operating modes

| Mode | Typical installation | I2C access |
|---|---|---|
| **Direct I2C** | Supervised or container | The Core container opens `/dev/i2c-1` itself. |
| **HAOS app bridge** | Home Assistant OS | The bridge app opens `/dev/i2c-1` and `/dev/gpiochipN`. |

#### Direct I2C

Home Assistant opens the bus itself. This suits **Home Assistant Supervised** or a container with the I2C device mapped in. The bus and address are entered during setup.

#### HAOS app bridge

On **Home Assistant OS**, the Core container normally cannot open the I2C device itself. The **NFC Reader (I2C) Bridge** app runs with access to `/dev/i2c-1` and `/dev/gpiochipN` and exposes a local HTTP API on the Supervisor network.

The integration still speaks the PN532 protocol; the bridge app only performs the I2C transactions and GPIO writes.

> [!IMPORTANT]
> The bridge app publishes **no host port** and has no authentication. It is reachable only through the internal Supervisor network and should not run with `host_network` or extra port mappings.

One reader per bus/address or bridge URL is supported. See **Installation → HAOS bridge app** for installation.

### Hardware

<p align="center">
  <img src="assets/pn532-nfc-rfid-v3-modul.jpg" alt="PN532 NFC RFID Module V3" width="480">
</p>

*PN532 NFC RFID Module V3*

#### Technical data

| Property | Value |
|---|---|
| Chip | NXP PN532 (80C51 core) |
| Frequency | 13.56 MHz |
| Interfaces | I2C, SPI, HSU (switchable) |
| I2C address | `0x24` (7 bit) |
| Supply voltage | 3.3–5 V DC |
| Logic level | 3.3 V; board includes a level shifter, check the specific module variant |
| Antenna | integrated PCB antenna |
| Read range | approx. 5–7 cm (depending on tag and antenna) |
| Supported standards | ISO/IEC 14443 A/B, FeliCa, NFCIP-1 |
| Dimensions (L × W × H) | approx. **42.7 × 40.4 × 4.0 mm** (PCB without pin headers) |
| Height with pin headers | depends on fitted headers, greater than 4 mm |
| Features | two mounting holes, mode switch |

The dimensions are taken from the [Elechouse PN532 V3 User Guide](https://www.elechouse.com/elechouse/images/product/PN532_module_V3/PN532_%20Manual_V3.pdf).

#### Set the PN532 to I2C

The PN532 must be in **I2C mode**. On the common red/yellow module boards, set the DIP switches:

| Switch | I2C position |
|---|---|
| `SEL0` | `1` (ON) |
| `SEL1` | `0` (OFF) |

Some boards label the mode directly as `I2C`. Check the silkscreen if unsure.

#### Wiring on the Raspberry Pi

This pinout applies to the 40-pin header on the Raspberry Pi 4 and 5:

| PN532 | Raspberry Pi | Physical pin |
|---|---|---|
| `VCC` | `3V3` | 1 |
| `GND` | `GND` | 6 |
| `SDA` | `GPIO2 (SDA)` | 3 |
| `SCL` | `GPIO3 (SCL)` | 5 |

> [!WARNING]
> Power the PN532 from **3.3 V**. Do not apply 5 V to the logic pins. Some modules have a regulator and tolerate 5 V on VCC; the logic levels remain 3.3 V. Check the datasheet of the specific module if unsure. A common ground is required.

#### Enable I2C

##### Home Assistant OS

On the Raspberry Pi boot partition, add to `config.txt`:

```ini
# config.txt
dtparam=i2c_arm=on
```

Also load `i2c-dev`, either through `CONFIG/modules/i2c-dev` on the boot partition or `/etc/modules-load.d/i2c-dev.conf`, then reboot. The bridge app must offer `/dev/i2c-1` in its device dropdown.

##### Raspberry Pi OS / Supervised

```bash
sudo raspi-config
# Interface Options → I2C → Yes
sudo reboot
```

Alternatively, set `dtparam=i2c_arm=on` in `/boot/firmware/config.txt` (older systems: `/boot/config.txt`), then check:

```bash
sudo i2cdetect -y 1
```

The reader must appear at `24`. If it does not, check wiring, power, DIP switches, and I2C activation.

#### Container access

Home Assistant Supervised runs privileged and normally bind-mounts `/dev` into the container. Check access with:

```bash
docker exec homeassistant python3 -c "import os; os.open('/dev/i2c-1', os.O_RDWR)"
```

No output and exit code 0 mean the container can open the bus. On `Permission denied`, grant access to the device (for example `--device=/dev/i2c-1` or privileged mode). This is a container configuration change, not an integration setting. On Home Assistant OS, use the bridge mode instead.

#### Feedback wiring (optional)

Feedback can use one of two GPIO controllers:

| Controller | Pins | Access |
|---|---|---|
| PN532 | `P32` or `P34` (P3 port) | through the existing I2C bus |
| Raspberry Pi | BCM `GPIO4`–`GPIO27` (excluding 14/15) | `/dev/gpiochipN` (default 0) in the Core container |

Raspberry Pi examples: BCM17 = physical pin 11, BCM27 = physical pin 13, GND = pin 9. Never drive a buzzer or LED directly from a GPIO with significant current; use a transistor/driver and a separate supply if needed. The GPIOs are 3.3 V logic and provide only a few milliamps. Connect a common ground.

The Raspberry Pi option talks to the Linux GPIO character device directly and adds no Python dependency. The Core container must see the device:

```bash
ls -l /dev/gpiochip*
docker exec homeassistant ls -l /dev/gpiochip*
```

Home Assistant Supervised normally bind-mounts `/dev`. If `/dev/gpiochip0` is missing in the container, the container configuration needs to grant access; this is not an integration setting.

In bridge mode, the bridge app selects the GPIO chip; the **Raspberry Pi GPIO chip** option is ignored. Pins remain BCM pins (`GPIO4`–`GPIO27`, excluding 14/15). Enable **Active low outputs** for active-low hardware.

### Installation

> [!WARNING]
> **Breaking change in 0.4.0:** The internal domain is now `nfc_reader_i2c`; the bridge app uses the slug `nfc_reader_i2c_bridge` and the hostname `nfc-reader-i2c-bridge`. Existing integration entries and the previous bridge app are not migrated automatically. Note your tag mappings first, remove the old integration entry and bridge app, then install and configure both again. Services, events, and entity IDs now use `nfc_reader_i2c...`.

#### Marketplace (recommended)

As of Home Assistant 2026.11, the former HACS is built into Home Assistant as the **Marketplace**. Custom repositories must be public and require a GitHub connection.

1. Go to **Settings → Marketplace**.
2. In the upper-right corner, select **Add from link**.
3. Enter `https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader` as the GitHub link and select **Add**.
4. If the type is not detected, select **Integration** under **Type**, then select **Add** again.
5. Open the repository and select **Install**. Setup usually opens immediately; otherwise go to **Settings → Devices & services → Add integration**.
6. If the integration does not appear immediately, restart Home Assistant.

> [!NOTE]
> The `hacs.json` file keeps its historical name. The Marketplace still reads exactly this metadata file.

The Marketplace installs **only the integration**, not apps. On HAOS, install the bridge app separately from the **App Store**.

#### Manual

1. Copy `custom_components/nfc_reader_i2c` to `/config/custom_components/nfc_reader_i2c`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and search for **NFC Reader (I2C)**.

Home Assistant installs `smbus2==0.6.1` automatically after the restart.

#### HAOS bridge app

Install this before setting up the integration on Home Assistant OS:

1. Open **Settings → Apps → Install app**.
2. Three-dot menu → **Repositories** → add `https://github.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader`.
3. Install and start **NFC Reader (I2C) Bridge**.

   > [!TIP]
   > If the bridge app is not listed, reload the repositories in the **App Store** or restart Home Assistant.

4. Under **Configuration**, select the I2C device (`/dev/i2c-1`), address (`36`), and GPIO device (`/dev/gpiochip0`; Pi 5 often `/dev/gpiochip4`).
5. The integration normally discovers the bridge app automatically. Otherwise choose **HAOS app bridge** and enter the bridge app URL, for example `http://nfc-reader-i2c-bridge:8765`.

The bridge app publishes no host port and has no authentication. See `nfc_reader_i2c_bridge/README.md` for details and the API.

### Setup

1. **Settings → Devices & services → Add integration**.
2. Choose **NFC Reader (I2C)**.
3. Choose the **Connection type**: **Direct I2C** or **HAOS app bridge**.
4. For direct I2C enter bus and address; for the bridge confirm or enter the URL.

| Field | Default | Meaning |
|---|---|---|
| Connection type | `Direct I2C` | Direct from the Core container or through the HAOS bridge app |
| I2C bus | `1` | Bus number; usually 1 on a Raspberry Pi |
| I2C address | `36` | 7-bit address in decimal; `0x24` = 36 |
| Bridge URL | – | for example `http://nfc-reader-i2c-bridge:8765`; no path or query |

The integration opens the connection and reads the PN532 firmware version. The entry is created only if the reader responds.

| Error | Cause |
|---|---|
| `bus_not_found` | `/dev/i2c-1` does not exist; I2C is not enabled |
| `permission_denied` | The container cannot open the I2C device |
| `cannot_connect` | No PN532 response; check wiring, power, address, and switches |
| `bridge_cannot_connect` | The bridge app is unreachable or the PN532 does not answer through it |
| `invalid_bridge_url` | Invalid URL; use `http://host:port` without a path |

One reader per bus/address or bridge URL is supported; a duplicate entry is rejected.

### Options

Open **Settings → Devices & services → NFC Reader (I2C) → Configure**. Changes apply immediately; no restart is needed.

| Option | Default | Description |
|---|---|---|
| Debug mode | off | Show chip and NDEF data; do not run mappings, events, or feedback |
| Read NDEF contents | on | Read NDEF messages from Type 2 tags |
| Debounce time | `2.0 s` | Minimum interval before the same tag triggers again (0–30 s) |
| Enable feedback | off | Drive a buzzer/LED through the selected GPIO controller |
| GPIO controller | `PN532` | `PN532` (P32/P34) or `Raspberry Pi` (BCM GPIO; direct or through the bridge) |
| Buzzer pin | `none` | `P32`/`P34` for PN532 or `GPIO4`–`GPIO27` for Raspberry Pi |
| LED pin | `none` | `P32`/`P34` for PN532 or `GPIO4`–`GPIO27` for Raspberry Pi |
| LED 2 pin | `none` | Optional: Raspberry Pi GPIO `GPIO4`–`GPIO27` |
| LED 2 meaning | – | Asked on a second step once a pin is set; `OK`, `Unknown tag`, `Error`, or `Fault` |
| LED 3 pin | `none` | Optional: Raspberry Pi GPIO `GPIO4`–`GPIO27` |
| LED 3 meaning | – | Asked on a second step once a pin is set; `OK`, `Unknown tag`, `Error`, or `Fault` |
| Raspberry Pi GPIO chip | `0` | `/dev/gpiochipN` for direct use; Pi 4 = 0, Pi 5 may be 4. The bridge app selects the chip in bridge mode. |
| Active low outputs | off | Invert the outputs for active-low hardware |
| Success pulses | `1` | Pulses after a mapping runs (0–5) |
| Unknown tag pulses | `2` | Pulses when no mapping matches (0–5) |
| Error pulses | `3` | Pulses when an action fails (0–5) |
| Pulse duration | `80 ms` | Length of each pulse (20–1000 ms) |
| Pause between pulses | `80 ms` | Pause between pulses (20–1000 ms) |

#### Second and third LED

LED 2 and LED 3 are optional. They always use Raspberry Pi GPIOs (directly or through the bridge), even when the buzzer and LED 1 use the PN532 pins P32/P34. This keeps the fault LED working when the PN532 itself does not respond.

| Meaning | Behavior |
|---|---|
| OK | Pulse pattern after a mapping runs |
| Unknown tag | Pulse pattern when no mapping matches |
| Error | Pulse pattern when an action fails |
| Fault | Steady light while the reader is offline; off after reconnecting |

The meaning is only asked on the second options step, and only for LEDs whose pin is not `none`. A new LED defaults to `OK`.

Pulse count, duration, and pause apply as for the buzzer and LED 1. The fault LED also stays active in debug mode because it reflects the hardware state.

#### Debug mode

- Polling and NDEF reading continue.
- The **Last tag** sensor updates; `debug`, `uid_bytes`, and `ndef_raw` attributes are added.
- No mappings run.
- No bus events and no event entity events are fired.
- No buzzer/LED feedback is played.
- No Home Assistant tag registry entries are created.

To create a mapping: enable debug, scan the tag, read the UID from the sensor or logs, disable debug, then add the mapping.

### Tag mappings

Mappings are **config subentries** of the integration entry:

1. Choose **Add tag mapping**.
2. Select a recently seen UID or enter one manually.
3. Add one or more Home Assistant actions.
4. Optionally set an NDEF filter.
5. Keep **Enabled** checked and save.

| Field | Meaning |
|---|---|
| Tag UID | 8, 14, or 20 hex characters (4, 7, or 10 bytes), optionally separated by `:` or `-` |
| Actions | One or more Home Assistant actions, e.g. `light.turn_on` |
| NDEF filter | Optional case-insensitive substring match against NDEF text and URI |
| Enabled | Disabled mappings are kept but do not trigger |

The UID is stored normalized (uppercase, no separators) and cannot be changed later. Create a new mapping for a different tag. Duplicate UIDs are rejected.

For each scan, the first **enabled** mapping whose UID matches and whose NDEF filter (if any) matches is used. Without a filter, the UID is enough. If NDEF reading is disabled or the tag has no NDEF data, only mappings without an NDEF filter can match.

### Entities, events, and services

Entity IDs depend on the device name; the following are examples:

| Entity | Type | Purpose |
|---|---|---|
| `sensor.nfc_reader_i2c_last_tag` | Sensor | UID of the last detected tag |
| `binary_sensor.nfc_reader_i2c_reader` | Binary sensor | PN532 connectivity |
| `event.nfc_reader_i2c_tag_scan` | Event | `scanned` or `unknown_tag` (outside debug mode) |
| `button.nfc_reader_i2c_test_signal` | Button | Play the success pattern for testing |

#### Last tag sensor attributes

| Attribute | Content |
|---|---|
| `tag_id` | UID with colons, e.g. `04:A2:B3:C4` |
| `tag_type` | Detected tag type, e.g. `Mifare Ultralight / NTAG` |
| `atqa` | ATQA as a hex string |
| `sak` | SAK as a hex string |
| `scanned_at` | Scan timestamp (ISO 8601) |
| `mapping` | Title of the mapping used, or `null` |
| `ndef_text` | First NDEF text |
| `ndef_uri` | First NDEF URI |
| `ndef_size` | NDEF message size in bytes |
| `ndef_error` | NDEF read error, or `null` |
| `ndef_records` | Records with type, text, URI, language, MIME, and payload hex |
| `debug` | Debug mode only: `true` |
| `uid_bytes` | Debug mode only: UID as hex without separators |
| `ndef_raw` | Debug mode only: raw NDEF message as hex |

#### Bus events

Outside debug mode, Home Assistant bus events are fired:

| Event | When |
|---|---|
| `nfc_reader_i2c_tag_scanned` | A mapping was found; its action is being run |
| `nfc_reader_i2c_unknown_tag` | No mapping matches |

Payload (excerpt):

```json
{
  "tag_id": "04:A2:B3:C4",
  "uid": "04A2B3C4",
  "tag_type": "Mifare Ultralight / NTAG",
  "atqa": "0x0044",
  "sak": "0x00",
  "timestamp": "2026-01-02T03:04:05+00:00",
  "ndef_text": "Hello",
  "ndef_uri": null,
  "ndef_size": 12,
  "ndef_records": [
    {
      "tnf": 1,
      "type": "T",
      "text": "Hello",
      "uri": null,
      "language": "en",
      "mime": null,
      "payload_hex": "02656E48656C6C6F"
    }
  ],
  "ndef_error": null,
  "mapped": true,
  "mapping": "04:A2:B3:C4"
}
```

#### Service `nfc_reader_i2c.beep`

```yaml
action: nfc_reader_i2c.beep
data:
  pattern: success   # success | unknown | error
```

The service plays the selected pattern on all configured readers. It is a no-op if feedback is disabled or no pins are configured. The **Test signal** button uses `success`.

#### Service `nfc_reader_i2c.write_tag`

Writes **one** text or URI record to an **NFC Forum Type 2** tag (NTAG213/215/216, Mifare Ultralight). Keep the tag on the reader for the whole operation. The target UID is required; a different tag is never written.

```yaml
action: nfc_reader_i2c.write_tag
data:
  tag_id: "04:A2:B3:C4"   # target UID, with or without colons
  text: "Hello"            # exactly one of text or uri
  language: en             # BCP 47, defaults to en
  timeout: 20              # 5–60 seconds
response_variable: write_result
```

Use `uri: "https://example.com"` instead of text for a URI record. A **dry run** validates the tag and payload without writing:

```yaml
action: nfc_reader_i2c.write_tag
data:
  tag_id: "04A2B3C4"
  uri: "https://example.com/door"
  dry_run: true
```

Only Home Assistant administrators may call the service. The response contains `tag_id`, `capacity`, `bytes`, `padded_bytes`, `pages`, `dry_run`, and `verified`. After writing, the NDEF TLV is read back byte for byte; `verified: true` is only returned after a match. The service writes **only the NDEF area from page 4** and never touches UID, capability container, lock, or OTP pages. Existing NDEF data is replaced; additional TLVs before the NDEF message are only overwritten with `force: true`.

> [!WARNING]
> Writing is destructive. Use `dry_run: true` first, keep the tag steady, and use `force` only after a backup. If the operation is interrupted, the tag may be partially written; the error reports how many pages were already written. The service never retries writes automatically.

#### Variables in mapping actions

Mapping actions receive `tag_id`, `uid`, `tag_type`, `atqa`, `sak`, `timestamp`, `ndef_text`, `ndef_uri`, `ndef_records`, `ndef_size`, `ndef_error`, `mapped`, and `mapping`.

```yaml
- action: notify.persistent_notification
  data:
    title: "NFC tag"
    message: "Tag {{ tag_id }} was scanned (NDEF: {{ ndef_text or 'none' }})."
```

### Automation examples

#### Event entity trigger

```yaml
alias: NFC tag in the hallway
triggers:
  - trigger: state
    entity_id: event.nfc_reader_i2c_tag_scan
conditions:
  - condition: template
    value_template: "{{ trigger.to_state.attributes.event_type == 'scanned' }}"
actions:
  - action: light.turn_on
    target:
      entity_id: light.hallway
mode: single
```

#### Bus event trigger

```yaml
alias: NFC tag 04:A2:B3:C4
triggers:
  - trigger: event
    event_type: nfc_reader_i2c_tag_scanned
    event_data:
      tag_id: "04:A2:B3:C4"
actions:
  - action: light.turn_on
    target:
      entity_id: light.hallway
mode: single
```

Do not run the same action both in a mapping and in a bus-event automation; it would run twice.

### NDEF support

Supported: **NFC Forum Type 2** tags such as NTAG213/215/216 and Mifare Ultralight.

- **Text records** (UTF-8 and UTF-16, with language code)
- **URI records** (all NFC Forum prefixes)
- **MIME records** of type `text/*`
- Multiple records per message; the first text and first URI are also exposed as `ndef_text`/`ndef_uri`

Writing supports **one** text or URI record per call. Not supported:

- Mifare Classic (NDEF cannot be read or written without keys)
- NFC Forum Type 4 / DESFire / JavaCard
- nested or chunked NDEF messages
- MIME, multiple, or chunked records when writing
- writing more than one tag at a time

Limits: up to 1008 bytes of NDEF data, a 2-second read timeout per tag, and a 20-second default write wait (configurable from 5 to 60 seconds). NDEF errors do not block a scan; they appear in `ndef_error`.

#### Writing NDEF

The `nfc_reader_i2c.write_tag` service writes text or a URI to a Type 2 tag. See [Service `nfc_reader_i2c.write_tag`](#service-nfc_reader_i2cwrite_tag) for details, examples, and safety notes. For a dashboard, use a script with variables so the target UID is not hard-coded in the button:

```yaml
# script.nfc_write_tag
sequence:
  - action: nfc_reader_i2c.write_tag
    data:
      tag_id: "{{ tag_id }}"
      text: "{{ text }}"
      language: en
      dry_run: "{{ dry_run | default(false) | bool }}"
    response_variable: result
  - action: notify.persistent_notification
    data:
      title: NFC tag
      message: "{{ result.tag_id }}: {{ result.pages }} page(s), verified={{ result.verified }}"
```

Values: `unsupported_tag_type`, `no_ndef`, `invalid_cc`, `unsupported_cc_version`, `read_protected`, `cc_truncated`, `tlv_truncated`, `record_truncated`, `chunked_not_supported`, `uri_prefix_invalid`, `text_truncated`, `uri_truncated`, `timeout`, `read_error`.

### Troubleshooting

#### No I2C bus found

- Check `/dev/i2c-*` in the container.
- Enable I2C on the Raspberry Pi and reboot.
- On Home Assistant OS, `/dev/i2c-1` is often unavailable in the Core container; use bridge mode.

#### `permission_denied`

- The container must be allowed to open `/dev/i2c-1`.
- On Supervised, run the container privileged or pass the device explicitly.
- Test: `docker exec homeassistant python3 -c "import os; os.open('/dev/i2c-1', os.O_RDWR)"`.

#### `cannot_connect` / reader offline

- Power the PN532 from 3.3 V; connect a common ground. Apply 5 V to VCC only, never to SDA/SCL.
- Check SDA/SCL and pull-ups (many modules include them). With long wires, also check 4.7–10 kΩ pull-ups to 3.3 V.
- Set the mode switch to I2C (V3: SEL0=1, SEL1=0; check the silkscreen).
- `sudo i2cdetect -y 1` must show `24`.
- The integration address must be `36` (decimal). `24` is `0x18` and is not the PN532 address.
- After three failures the binary sensor reports offline; the integration keeps retrying and reconnects automatically.

#### `Pn532TimeoutError` / PN532 never becomes ready

- Read `sudo i2ctransfer -y 1 r1@0x24`: `0x01` means ready, `0x00` means busy or no answer. Repeated `0x00` → check power, mode switch, and reset; the address alone does not prove that the PN532 accepts commands.
- ACK test (power-cycle the PN532 afterwards because a firmware response is still pending):
  ```bash
  sudo i2ctransfer -y 1 w9@0x24 0x00 0x00 0xff 0x02 0xfe 0xd4 0x02 0x2a 0x00
  sleep 0.1
  sudo i2ctransfer -y 1 r7@0x24
  ```
  Expected: `0x01 0x00 0x00 0xff 0x00 0xff 0x00`. If you get `0x00 ...` or an I2C error instead, the integration's frame parser is not the cause.
- Check `dmesg | grep -i i2c` for `clock stretch timeout`, `NAK`, or `error`.
- With the bridge, also check the bridge app log and `/health`.

#### No NDEF data

- The tag must be Type 2 (NTAG/Ultralight), not Mifare Classic or DESFire.
- The tag must be NDEF-formatted and contain an NDEF TLV.
- Enable debug mode and inspect `ndef_error` and `ndef_raw`.
- With `read_protected` or `timeout`, try another tag or re-apply the tag.

#### No feedback

- Enable feedback, select the matching **GPIO controller**, and select at least one pin (buzzer or LED).
- For PN532 use `P32`/`P34`; P32 may be used for REQ/wakeup on some boards, then try P34.
- For Raspberry Pi use a BCM pin `GPIO4`–`GPIO27` and make sure `/dev/gpiochip0` is visible in the Core container.
- Set active-low correctly for the hardware.
- Use the **Test signal** button or the `nfc_reader_i2c.beep` service.
- Drive buzzers/LEDs through a transistor or driver; the GPIOs are weak.

#### Tag triggers only once

This is intended while the tag stays on the reader. Remove and re-apply the tag, then wait for the debounce time. Lower the debounce time for faster repeats.

### Diagnostics

**Settings → Devices & services → NFC Reader (I2C) → Download diagnostics** returns JSON with entry data/options, firmware, connectivity, the last scan (tag type, ATQA/SAK, NDEF size/error), last mapping, recent UIDs, and mappings. Actions, tag UIDs, NDEF text/URI/raw data, record payloads, and NDEF filters are replaced with `**REDACTED**`; entry data, options, firmware, and connectivity remain visible.

### Development

The protocol, NDEF, tag, presence, feedback, options, and mapping logic is testable without Home Assistant. Tests stub the package so `__init__.py` does not import Home Assistant.

```bash
python -m pip install -r requirements_test.txt
python -m pytest tests -q
python -m compileall -q custom_components
```

Tested with Python 3.15; the integration itself runs on the Python version shipped with Home Assistant 2026.11. A full Home Assistant startup and real hardware tests require the Raspberry Pi.

CI runs the tests and Hassfest on every push and pull request; Marketplace validation uses the official `hacs/action`.

The project structure is listed at the end of this file.

[Deutsche Version](#deutsch)

---

## Projektstruktur / Project structure

```text
.github/workflows/
  ci.yml             Tests, Hassfest and Marketplace validation
custom_components/nfc_reader_i2c/
  __init__.py        Setup, services, runtime data
  config_flow.py     Setup, options, mapping subentries
  const.py           Constants and ReaderOptions
  reader.py          Polling, NDEF reading/writing, dispatch, feedback
  pn532.py           PN532 I2C protocol
  ndef_write.py      NDEF encoding and Type 2 write planning
  transport.py       smbus2 transport
  bridge.py          HTTP client for the bridge app and remote GPIO
  ndef.py            NDEF / Type 2 parser
  tag.py             UID normalization and tag model
  presence.py        Presence and debounce
  feedback.py        GPIO patterns
  gpio.py            Raspberry Pi GPIO (Linux character device)
  mapping.py         Mapping lookup and action execution
  sensor.py          Last tag
  binary_sensor.py   Connectivity
  event.py           Scan event
  button.py          Feedback test
  diagnostics.py     Diagnostics
  manifest.json
  services.yaml
  strings.json
  translations/
    de.json
    en.json
  brand/
    icon.png          Marketplace / Home Assistant icon
nfc_reader_i2c_bridge/  HAOS bridge app: I2C / GPIO HTTP bridge
  config.yaml
  Dockerfile
  bridge.py           HTTP server and I2C transactions
  gpio_backend.py     Linux GPIO in the bridge app
  apparmor.txt
  README.md
  translations/
    de.yaml
    en.yaml
repository.yaml       App Store repository
tests/                Unit tests without Home Assistant
docs/wiki/            Vollständige Wiki-Seiten (Deutsch)
assets/icon.svg
hacs.json             Marketplace metadata (filename retained)
requirements_test.txt
pyproject.toml
```
