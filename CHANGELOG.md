# Changelog

**Versie:** 0.1.2

Alle belangrijke wijzigingen per versie staan hier. Het formaat volgt [Keep a Changelog](https://keepachangelog.com/nl/1.1.0/) en de versienummering volgt [Semantic Versioning](https://semver.org/lang/nl/).

## [0.1.2] - 2026-12-06

### Gewijzigd
- De setup slaagt altijd, ook als de fiets offline is. Geen "Instellen mislukt" meer na een herstart van Home Assistant.
- Verbinden gebeurt op de achtergrond. Een Bluetooth-callback van Home Assistant detecteert wanneer de fiets adverteert, en de integratie verbindt dan automatisch.
- Sensoren zijn "niet beschikbaar" als de fiets niet verbonden is. De binaire sensor "Verbonden" blijft zichtbaar en staat dan uit.
- Na een verbindingsverlies wordt automatisch opnieuw verbonden. Herladen is niet meer nodig.
- Verwijderd: `UPDATE_INTERVAL` en de first refresh.

## [0.1.1] - 2026-12-06

### Toegevoegd
- Eerste werkende opzet van de custom integratie.
- Config flow die het Bluetooth-MAC-adres vraagt.
- BLE-client met handshake (challenge-response met AES, overgenomen uit de Arduino-sketch).
- Polling van dataframes elke 2 seconden.
- Sensoren: assist, snelheid, motortemperatuur, batterij, recuperatie, trapvermogen, cadans, ritafstand en ritduur.
- Binaire sensor "Verbonden".
- Automatische reconnect via de coordinator.

### Nog niet getest
- Handshake en dataparsing zijn nog niet geverifieerd op een echte fiets.
