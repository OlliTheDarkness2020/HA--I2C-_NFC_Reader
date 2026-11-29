# Hardware

<p align="center">
  <img src="https://raw.githubusercontent.com/OlliTheDarkness2020/HA--I2C-_NFC_Reader/main/assets/pn532-nfc-rfid-v3-modul.jpg" alt="PN532 NFC RFID Modul V3" width="480">
</p>

*PN532 NFC RFID Modul V3*

## Technische Daten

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

## PN532 auf I2C stellen

Bei den üblichen roten/gelben Modul-Boards:

| Schalter | Stellung für I2C |
|---|---|
| `SEL0` | `1` (ON) |
| `SEL1` | `0` (OFF) |

Manche Boards beschriften den Modus direkt mit `I2C`. Im Zweifel die Platine prüfen.

## Verkabelung am Raspberry Pi

Die Belegung gilt für den 40-Pin-Header von Raspberry Pi 4 und 5:

| PN532 | Raspberry Pi | Physischer Pin |
|---|---|---|
| `VCC` | `3V3` | 1 |
| `GND` | `GND` | 6 |
| `SDA` | `GPIO2 (SDA)` | 3 |
| `SCL` | `GPIO3 (SCL)` | 5 |

> [!WARNING]
> Den PN532 mit **3,3 V** versorgen. Keine 5 V an die Logikpins anlegen. Einige Module haben einen Regler und vertragen 5 V an VCC; die Logikpegel bleiben trotzdem 3,3 V. Im Zweifel das Datenblatt prüfen. Eine gemeinsame Masse ist erforderlich.

Viele Module haben bereits Pull-ups. Bei langen Leitungen oder mehreren Teilnehmern die Buslast prüfen.

## I2C aktivieren

### Home Assistant OS

Auf der Boot-Partition in `config.txt` ergänzen:

```ini
# config.txt
dtparam=i2c_arm=on
```

Zusätzlich `i2c-dev` laden, z. B. über `CONFIG/modules/i2c-dev` auf der Boot-Partition oder `/etc/modules-load.d/i2c-dev.conf`. Danach neu starten.

### Raspberry Pi OS / Supervised

```bash
sudo raspi-config
# Interface Options → I2C → Yes
sudo reboot
```

Alternativ `dtparam=i2c_arm=on` in `/boot/firmware/config.txt` (älter: `/boot/config.txt`) setzen.

### Prüfen

```bash
ls /dev/i2c-*
sudo i2cdetect -y 1
```

Der Leser muss bei `24` erscheinen. Bleibt das Feld leer: Verkabelung, Strom, DIP-Schalter und I2C-Aktivierung prüfen.

## Container-Zugriff

Home Assistant Supervised läuft privilegiert und bindet `/dev` normalerweise ein. Test:

```bash
docker exec homeassistant python3 -c "import os; os.open('/dev/i2c-1', os.O_RDWR)"
```

Keine Ausgabe und Exit-Code 0 bedeuten Zugriff. Bei `Permission denied` das Gerät durchreichen oder privilegierten Betrieb verwenden. Unter Home Assistant OS ist die [Bridge](Add-on-Bridge.md) der bessere Weg.

## GPIO-Feedback

### PN532

- `P32` oder `P34` als Buzzer-/LED-Pin wählen.
- `P32` wird auf manchen Boards für REQ/Wakeup genutzt; dann `P34` verwenden.
- Die PN532-GPIOs sind schwach; Buzzer/LED über Transistor oder Treiber betreiben.

### Raspberry Pi

- BCM-Pins `GPIO4`–`GPIO27` verwenden.
- Im Direct-Modus muss `/dev/gpiochip0` (Pi 4) bzw. ggf. `gpiochip4` (Pi 5) sichtbar sein.
- Im Bridge-Modus wählt die Bridge-App den Chip; die Integration sendet nur logische Pegel.
- Bei Active-Low-Hardware die Option **Active Low** aktivieren.

| Signal | PN532 | Raspberry Pi (BCM) |
|---|---|---|
| Buzzer | `P32`/`P34` | `GPIO4`–`GPIO27` |
| LED | `P32`/`P34` | `GPIO4`–`GPIO27` |
| LED 2 | — | `GPIO4`–`GPIO27` |
| LED 3 | — | `GPIO4`–`GPIO27` |

LED 2 und LED 3 nutzen immer den Raspberry Pi (direkt oder über die Bridge), auch wenn Buzzer und LED 1 am PN532 hängen.

> [!TIP]
> Immer gemeinsame Masse verwenden. Die GPIOs nicht direkt mit hohen Lasten belasten.

## Raspberry Pi 5

Das GPIO-Character-Device heißt häufig `/dev/gpiochip4` statt `/dev/gpiochip0`. Die Auswahl muss zum vorhandenen Gerät passen. Im Bridge-Modus wird der Chip in der Bridge-App gewählt.

## Nächste Schritte

- [Installation](Installation.md)
- [Einrichtung und Optionen](Einrichtung-und-Optionen.md)
- [Fehlerbehebung](Fehlerbehebung.md)