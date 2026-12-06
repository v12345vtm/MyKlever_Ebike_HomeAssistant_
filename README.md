# Klever e-bike voor Home Assistant

**Versie:** 0.1.1

Een niet-officiële custom integratie die live data van een Klever e-bike via Bluetooth Low Energy (BLE) uitleest en als sensoren in Home Assistant zet.

> Deze integratie is niet gemaakt, goedgekeurd of ondersteund door Klever. Gebruik is op eigen risico.

## Wat je krijgt

| Entiteit | Omschrijving |
|---|---|
| Verbonden | Binaire sensor: is de fiets verbonden en geauthenticeerd |
| Assist | Ondersteuningsniveau (N, Eco, Tour, Max) |
| Snelheid | km/u |
| Motortemperatuur | °C |
| Batterij | % |
| Recuperatie | Ruwe waarde |
| Trapvermogen | W |
| Cadans | rpm |
| Ritafstand | km, reset bij een nieuwe rit |
| Ritduur | seconden |

## Vereisten

- Home Assistant 2024.4 of nieuwer (in verband met `runtime_data`)
- Bluetooth in bereik van HA, via een ingebouwde adapter of een **ESPHome Bluetooth proxy**
- Het pairing-token van je fiets
- De Klever-app mag de fiets niet tegelijk verbonden houden. Veel fietsen accepteren maar één BLE-verbinding tegelijk.

## Installatie

1. Kopieer de map `custom_components/klever/` naar de map `config/custom_components/` van Home Assistant.
2. Vul je token in `const.py` in bij `PAIR_TOKEN`.
3. Herstart Home Assistant.
4. Ga naar **Instellingen → Apparaten en diensten → Integratie toevoegen** en zoek **Klever e-bike**.
5. Vul het Bluetooth-MAC-adres van je fiets in.

### Logging inschakelen (bij problemen)

```yaml
logger:
  default: info
  logs:
    custom_components.klever: debug
```

## Werking

- De integratie maakt verbinding via de dichtstbijzijnde Bluetooth-route. Dat kan de ingebouwde adapter zijn of een ESPHome-proxy.
- Na de handshake vraagt de integratie elke 2 seconden om data.
- Bij verbreking probeert de coordinator elke 30 seconden opnieuw verbinding te maken.

## Bekende beperkingen

- Het protocol is via reverse engineering vastgesteld. Een firmware-update van Klever kan het laten breken.
- Automatische herkenning (discovery) is nog niet ingebouwd. Je voegt de fiets handmatig toe via het MAC-adres.
- Het serienummer wordt intern bewaard maar niet als entiteit getoond.

## Privacy en veiligheid

`const.py` bevat je pairing-token en sleutels. **Deel dit bestand niet** als je de code publiceert. Voeg het toe aan `.gitignore` en publiceer een versie met een placeholder.

## Ontwikkeling

Zie [CHANGELOG.md](CHANGELOG.md) voor de versiegeschiedenis.



 ## A Klever2Mqtt sketsh is available so a single ESP32-C3 can cummunicate to 3th party via MQTT
- insert token first
- What the bridge does: the `Klever-Setup` hotspot, Wi-Fi and bike selection, live data, MQTT discovery, and automatic reconnects.
- Requirements and step-by-step installation, including the board settings and library versions.
- The web setup flow, from connecting to the hotspot to checking the live table.
- A list of files and their purpose, plus the web API endpoints.
- Troubleshooting for the common errors: the AES self-test, a bike that doesn't appear in the scan, handshake time-outs, and missing entities in Home Assistant.

The README describes the firmware as it is now, so it hasn't been tested on a bike yet. If you find a step that doesn't match what you see, tell me and I'll update the README.
