# Changelog

**Versie:** 0.1.1

Alle belangrijke wijzigingen per versie staan hier. Het formaat volgt [Keep a Changelog](https://keepachangelog.com/nl/1.1.0/) en de versienummering volgt [Semantic Versioning](https://semver.org/lang/nl/).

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
