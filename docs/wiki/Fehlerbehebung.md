# Fehlerbehebung

Zuerst klären, in welchem Modus der Reader läuft: **Direct I2C** oder **HAOS-Bridge**. Viele Fehler liegen eine Ebene vor der Integration.

## Kein I2C-Bus gefunden

- Im Container `ls /dev/i2c-*` prüfen.
- I2C am Raspberry Pi aktivieren und neu starten.
- Unter **Home Assistant OS** ist `/dev/i2c-1` im Core-Container oft nicht verfügbar. Dann die [Bridge](Add-on-Bridge.md) verwenden.

## `permission_denied`

- Der Container muss `/dev/i2c-1` öffnen dürfen.
- Unter Supervised das Gerät durchreichen oder privilegierten Betrieb verwenden.
- Test:

```bash
docker exec homeassistant python3 -c "import os; os.open('/dev/i2c-1', os.O_RDWR)"
```

## `cannot_connect` / Leser offline

1. PN532 mit **3,3 V** versorgen; GND gemeinsam. 5 V nur an VCC, nie an SDA/SCL.
2. SDA/SCL nicht vertauscht; Pull-ups prüfen (bei langen Leitungen 4,7–10 kΩ nach 3,3 V).
3. Modusschalter auf I2C: `SEL0=1`, `SEL1=0` (Beschriftung der Platine prüfen).
4. `sudo i2cdetect -y 1` muss `24` zeigen.
5. Adresse in der Integration: `36` (dezimal) bzw. `0x24`. `24` wäre `0x18` und ist falsch.

Nach drei Fehlversuchen meldet der Binärsensor **offline**. Die Integration versucht automatisch weiter und verbindet sich nach Erfolg wieder.

## `Pn532TimeoutError` / PN532 wird nicht bereit

- `sudo i2ctransfer -y 1 r1@0x24`: `0x01` = bereit, `0x00` = beschäftigt oder keine Antwort. Wiederholt `0x00` → Strom, Modusschalter und Reset prüfen.
- ACK-Test (danach den PN532 kurz stromlos machen):

  ```bash
  sudo i2ctransfer -y 1 w9@0x24 0x00 0x00 0xff 0x02 0xfe 0xd4 0x02 0x2a 0x00
  sleep 0.1
  sudo i2ctransfer -y 1 r7@0x24
  ```

  Erwartet: `0x01 0x00 0x00 0xff 0x00 0xff 0x00`. Bei `0x00 ...` oder einem I2C-Fehler liegt es nicht an der Frame-Auswertung.
- `dmesg | grep -i i2c` auf `clock stretch timeout`, `NAK` oder `error` prüfen.
- Bei der Bridge das Protokoll der Bridge-App und `/health` prüfen.

## Bridge wird nicht gefunden

- Bridge-App starten; die automatische Erkennung wird beim Start erneut gesendet.
- Alternativ in der Integration **HAOS-App-Bridge** wählen und die URL manuell eintragen, z. B. `http://nfc-reader-i2c-bridge:8765`.
- Prüfen, ob die Bridge-App läuft und `/dev/i2c-1` im Geräte-Dropdown ausgewählt ist.
- Kein LAN-Port: Die Bridge ist nur im Supervisor-Netz erreichbar.

## PN532 antwortet nicht

| Prüfung | Erwartung |
|---|---|
| Versorgung | 3,3 V, gemeinsame Masse |
| DIP-Schalter | I2C |
| I2C-Adresse | `0x24` (36) |
| Bus | `/dev/i2c-1` sichtbar |
| Verkabelung | SDA/SCL korrekt, Pull-ups |

## NDEF wird nicht angezeigt

- Der Tag muss ein **Type-2-Tag** sein (NTAG/Ultralight), kein Mifare Classic oder DESFire.
- Der Tag muss NDEF-formatiert sein und einen NDEF-TLV enthalten.
- Debug-Modus einschalten und `ndef_error` sowie `ndef_raw` prüfen.
- Bei `read_protected` oder `timeout`: anderen Tag testen oder Tag erneut auflegen.

Vollständige Liste: [NDEF](NDEF.md).

## Rückmeldung funktioniert nicht

- Rückmeldung aktivieren.
- Passenden **GPIO-Controller** wählen.
- Mindestens einen Pin (Buzzer oder LED) auswählen.
- PN532: `P32`/`P34`; P32 ggf. REQ/Wakeup, dann P34.
- Raspberry Pi: BCM-Pin `GPIO4`–`GPIO27`, `/dev/gpiochipN` sichtbar.
- Active-Low passend zur Hardware setzen.
- **Signal testen** oder `nfc_reader_i2c.beep` verwenden.
- Buzzer/LED über Transistor/Treiber betreiben; GPIOs sind schwach.

## Derselbe Tag löst nur einmal aus

Das ist beabsichtigt. Solange der Tag auf dem Leser bleibt, wird er nicht erneut ausgelöst. Erst nach Entfernen, erneutem Auflegen und Ablauf der Entprellzeit startet er wieder. Für schnellere Wiederholungen die Entprellzeit reduzieren.

## Aktion läuft nicht

1. Im Debug-Modus prüfen, ob die UID erkannt wird.
2. Prüfen, ob die Zuordnung **aktiv** ist und die UID exakt passt.
3. NDEF-Filter prüfen; ggf. vorübergehend entfernen.
4. Aktion in **Entwicklerwerkzeuge → Aktionen** testen.
5. Logs und Automatisierungs-Trace prüfen.

## Aktion läuft doppelt

Die Aktion ist möglicherweise sowohl in der Tag-Zuordnung als auch in einer Automatisierung auf `nfc_reader_i2c_tag_scanned` hinterlegt. Nur eine Stelle verwenden.

## Logs

- **Einstellungen → System → Protokolle** nach `nfc_reader_i2c` durchsuchen.
- Bei I2C-Problemen zuerst den Bus testen, dann die Integration.
- Bei Bridge-Problemen die Protokolle der Bridge-App prüfen.

## Diagnose

Die [Diagnose](Diagnose.md) enthält Optionen, Firmware, Verbindungsstatus, letzten Scan und Zuordnungen. Aktionen, Tag-UIDs und NDEF-Inhalte sind redigiert.

## Nächste Schritte

- [Diagnose](Diagnose.md)
- [Hardware](Hardware.md)
- [Bridge-App](Add-on-Bridge.md)
