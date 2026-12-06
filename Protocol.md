# 🚴‍♂️ Klever BLE Protocol Handleiding (v1.0)

Dit document beschrijft alles wat we samen hebben ontdekt over het BLE-protocol van de Klever e-bike. Het is een reverse-engineered specificatie gebaseerd op de APK (`com.klevermobility.dashboard2`) en Wireshark-captures.

---

## 1. Transportlaag

De fiets gebruikt de **Nordic UART Service (NUS)** — in feite een draadloze seriële kabel met een request-response model.

| Richting | UUID | Handle | Type |
|----------|------|--------|------|
| ESP32 → Fiets (schrijven) | `6e400002-b5a3-f393-e0a9-e50e24dcca9e` | `0x0010` | Write Command |
| Fiets → ESP32 (lezen) | `6e400003-b5a3-f393-e0a9-e50e24dcca9e` | `0x000D` | Notify |
| Service | `6e400001-b5a3-f393-e0a9-e50e24dcca9e` | — | — |

**Belangrijke eigenschappen:**
- **MTU:** 517 bytes (moet worden aangevraagd, anders worden grotere pakketten gesplitst).
- **Delay na verbinden:** ~500ms wachten voordat je commando's stuurt (de fiets heeft tijd nodig om op te starten).
- **CRC:** **GEEN**. Er zit géén checksum in de payload. De Bluetooth-chip (Link Layer) regelt foutcorrectie op lager niveau. Dit is een veelgemaakte fout bij reverse engineering.
- **Endianness:** Meerbyte-waarden worden als **Little Endian** verstuurd (laagste byte eerst).
- **Geen lengteveld:** De `header byte` van het antwoord geeft aan hoeveel bytes data volgen.

---

## 2. Authenticatie (Handshake)

Zonder deze stap stuurt de fiets géén data.

### 2.1 Stap 1: Token sturen
```
ESP32 → Fiets:  CF 10 [Token als ASCII, gepad met nullen tot 16 bytes]
```
- **`CF 10`** = "Start Authenticatie"
- **Token** = 15-cijferige string (bijv. `310612729205832`). Dit is een vast token dat tijdens de eerste pairing met de app is opgeslagen.

### 2.2 Stap 2: Challenge ontvangen
```
Fiets → ESP32:  D0 90 [16 bytes willekeurige ciphertext0]
```
- **`D0 90`** = "Hier is mijn uitdaging"
- **Ciphertext0** = 16 willekeurige bytes.

### 2.3 Stap 3: Response berekenen (AES-CTR)
De berekening bestaat uit 3 stappen met vaste sleutels:

**Vaste constanten:**
```
KEY0    = C3 55 63 42 FB A7 94 DE F1 7E 5C CF 91 47 AA 5F
NONCE0  = 18 B3 D0 7E 82 8D E3 7B 4B 4E A4 A4 5B 85 5F C5
```

**Pseudocode:**
```
1. PaddedToken   = Token (ASCII) + null-bytes tot 16 bytes
2. Key1          = AES_ECB(KEY0, NONCE0[0..11] + BE32(NONCE0[12..15] + 0)) XOR PaddedToken
3. Plain0        = AES_ECB(Key1, NONCE0[0..11] + BE32(NONCE0[12..15] + 1)) XOR Ciphertext0
4. Ciphertext1   = AES_ECB(Key1, NONCE0[0..11] + BE32(NONCE0[12..15] + 2)) XOR Plain0
```

**Counter-uitleg:** De laatste 4 bytes van de nonce (`0x5F 0xC5` → `0x5FC5`) worden als Big Endian getal gezien en opgeteld met de counter (0, 1 of 2). Dit is de AES-CTR-modus die handmatig is geïmplementeerd.

### 2.4 Stap 4: Response versturen
```
ESP32 → Fiets:  D0 11 [Ciphertext1 (16 bytes)]
```

### 2.5 Stap 5: Bevestiging
```
Fiets → ESP32:  C0 91   ← ✅ Succes!
Fiets → ESP32:  E0 91   ← ❌ Fout (token of berekening onjuist)
```

Na `C0 91` ben je ingelogd en kun je commando's sturen.

---

## 3. Commando-structuur

Alle commando's volgen hetzelfde patroon:

```
[Command Byte] [Sub-command] [Payload...]
```

### 3.1 Command Bytes Overzicht

| Byte | Betekenis | Voorbeeld |
|------|-----------|-----------|
| `C0` | Algemene info | `C0 01` = Bike info |
| `C1` | Parameter/status | `C1 03 11` = Keyless status |
| `C3` | Data request (3 items) | `C3 03 01 03 04` |
| `C6` | Data request (6 items) | Zeldzaam |
| `C7` | Data request (7 items) | — |
| `C9` | Data request (9 items) | `C9 03 00 01 03 ...` |
| `CF` | Authenticatie | `CF 10` + token |
| `D0` | Challenge response | `D0 11` + ciphertext |

**Belangrijk:** Voor de `C?-commando's` (data request) geldt:
- De eerste byte is **`0xC0 | aantal_items`**.
- Bij 9 items wordt dit dus `0xC9`.
- De tweede byte is altijd `0x03` (= "Get Item Report").

---

## 4. Bekende Commando's

### 4.1 Bike Info opvragen
```
ESP32 → Fiets:  C0 01
```

**Antwoord komt in twee delen:**

Deel 1:
```
Fiets → ESP32:  92 81 [12 bytes modelnaam] [begin serienummer]
```
- Bytes 2-13: modelnaam (ASCII, gepad met nullen)
- Bytes 14-einde: begin van serienummer

Deel 2:
```
Fiets → ESP32:  46 01 [6 bytes rest van serienummer]
```

**Voorbeeld:**
```
92 81 42 20 53 70 65 65 64 00 20 20 20 20 43 34 30 31 31 31
     └─────────────────────────────────┘ └──────────────────
     "B Speed"                           begin serienummer "C4011"
46 01 38 39 30 33 35 31
     └─────────────────────
     "890351" → totaal: "C40111890351"
```

### 4.2 Data opvragen
```
ESP32 → Fiets:  [0xC0 | n] 03 [item1] [item2] ... [itemN]
```

### 4.3 Keyless status opvragen
```
ESP32 → Fiets:  C1 03 11
```
Dit is een **parameter** commando. Response-formaat is nog niet volledig in kaart gebracht, maar begint met `C1 83`.

---

## 5. Item Codes (Data Requests)

Na `C? 03` volgen één of meer van deze codes. De volgorde van het antwoord is **gelijk aan de volgorde van je request**.

| Code | Naam | Grootte | Interpretatie |
|------|------|---------|---------------|
| `00` | Assist | 1 byte | 0=N, 1=Eco, 2=Tour, 3=Max |
| `01` | Speed | 2 bytes | Little Endian, **delen door 10** (dus `140` = 14.0 km/u) |
| `02` | Time | 0 bytes | Ongebruikt |
| `03` | Motor Temp | 1 byte | °C |
| `04` | Battery | 1 byte | Percentage 0-100 |
| `05` | Recuperation | 2 bytes | Regeneratief vermogen |
| `06` | Ride Power | 2 bytes | Trapvermogen in Watt |
| `07` | Cadence | 1 byte | rpm |
| `08` | Total Distance | 4 bytes | Little Endian, **cm, delen door 100.000** voor km |
| `09` | Trip Time | 4 bytes | Seconden |
| `0A` | Trip Consumption | 1 byte | Batterijverbruik tijdens rit |
| `0B` | Economy | 2 bytes | **Delen door 10** |
| `0C` | Trip Avg Speed | 2 bytes | Gemiddelde snelheid |
| `0D` | Trip Max Speed | 2 bytes | Topsnelheid |
| `0E` | Motor Consumption | 1 byte | Motorverbruik |
| `0F` | Regen Power | 1 byte | Teruggewonnen vermogen |
| `10` | Calories | 4 bytes | Verbrande calorieën |
| `11` | Keyless | 1 byte | 0=vergrendeld, 1=ontgrendeld |
| `12` | Error Code | 1 byte | 0 = geen fout |

---

## 6. Response-structuur

### 6.1 Header Byte
Alle antwoorden beginnen met een byte van de vorm `0xC0 | n`, waarbij `n` het **aantal databytes** in de payload is.

| Header | Betekenis |
|--------|-----------|
| `C4 83` | 4 bytes data volgen |
| `C9 83` | 9 bytes data volgen |
| `CE 83` | 14 bytes data volgen |
| `D2 83` | 18 bytes data volgen |
| `92 81` | Bike info deel 1 (speciale header) |
| `46 01` | Bike info deel 2 (speciale header) |

**Belangrijk:** Het `83`-byte is de status. `83` = OK. Andere waarden (`81`, `91`, `E0`) zijn speciale gevallen.

### 6.2 Byte-Volgorde in Data-Response
De data komt **in dezelfde volgorde** als je items hebt aangevraagd. Voorbeeld:

**Request:**
```
C3 03 01 03 04   (vraag: snelheid, temperatuur, batterij)
```

**Response:**
```
C4 83 [speed_lo] [speed_hi] [temp] [batt]
```

### 6.3 Gesplitste Pakketten
Grotere responses (>20 bytes) worden soms in **twee notifications** verstuurd:
1. Eerste notification: begint met `92 83` of vergelijkbaar (`0x80-0xBF` range).
2. Tweede notification: begint met `49 01` of `C9 83` (`0x00-0x7F` range).

**Fix:** Voeg de twee payloads samen vóór het parsen. De `b0 & 0xC0` bits vertellen welk deel het is.

### 6.4 ACK-pakketten (negeren)
De fiets stuurt soms extra status-pakketten die je moet negeren:
```
C9 83 00 00 00 00 00 00 00 00 00   ← "OK, ik heb je request ontvangen"
C0 06                              ← Periodieke status
```

---

## 7. Foutafhandeling

| Response | Betekenis | Actie |
|----------|-----------|-------|
| `E0 91` | Authenticatie mislukt | Token/berekening controleren, opnieuw proberen |
| `C0 91` | Authenticatie geslaagd | Doorgaan met commando's |
| `C0 06` | Status OK | Negeren |
| `C9 83 00...` | ACK (9 nul-bytes) | Negeren |
| Geen antwoord binnen 5s | Timeout | Opnieuw verbinden |
| `reason=531` (BLE) | Verbinding verbroken door fiets | Reconnect, meestal auth-probleem |

---

## 8. Wat we nog NIET weten

Dit zijn de gebieden waar we nog geen definitief antwoord hebben. Je zult zelf in JADX moeten duiken om ze te ontdekken:

### 8.1 Parameters wijzigen
We weten hoe we ze **lezen** (bijv. `C1 03 11` voor keyless status), maar niet hoe we ze **schrijven** (verlichting aan, turbo aan, max snelheid aanpassen, etc.).

**Waar te zoeken in JADX:**
- Klasse `com.softchef.rxble.DataTransmission`
- Methoden met namen als `setLight`, `setTurbo`, `setMaxSpeed`, `toggleLight`
- Return-waarde is je `byte[]` commando

### 8.2 Logboek uitlezen
Er is een `sendRequireDump()` functie in de APK (`{0xDF, 0x00, 0x20, 0x00}`), maar het is onduidelijk wat dit doet. Mogelijk vraagt dit een volledige log op.

### 8.3 Firmware versie opvragen
Commando `C0 02` zou de BLE-versie moeten opvragen (bevestigd in APK), maar we hebben het niet getest.

### 8.4 DFU (Firmware Update)
Commando `C0 08` zet de fiets in DFU-modus. **NIET DOEN** tenzij je echt firmware wilt updaten — dit kan de fiets bricken.

---

## 9. Referentie-implementatie (C++)

Hier zijn de kernfuncties die je in elke ESP32-sketch nodig hebt:

```cpp
// === AUTHENTICATIE ===
void sendStartAuthen(const char* token) {
    uint8_t frame[2 + 48];
    frame[0] = 0xCF; frame[1] = 0x10;
    memcpy(frame + 2, token, strlen(token));
    writeValue(frame, 2 + strlen(token));
}

void sendChallengeResponse(uint8_t* challenge) {
    // challenge bevat de 16 bytes na D0 90
    uint8_t padded_token[16] = {0};
    memcpy(padded_token, PAIR_TOKEN, strlen(PAIR_TOKEN));
    
    uint8_t key1[16], plain0[16], ciphertext1[16];
    encryptStep(KEY0, 0, padded_token, NONCE0, key1);
    encryptStep(key1, 1, challenge, NONCE0, plain0);
    encryptStep(key1, 2, plain0, NONCE0, ciphertext1);
    
    uint8_t resp[18];
    resp[0] = 0xD0; resp[1] = 0x11;
    memcpy(resp + 2, ciphertext1, 16);
    writeValue(resp, 18);
}

// === DATA REQUEST ===
void requestData(uint8_t* items, uint8_t count) {
    uint8_t cmd[2 + 63];
    cmd[0] = 0xC0 | count;  // Header
    cmd[1] = 0x03;          // Get Item Report
    memcpy(cmd + 2, items, count);
    writeValue(cmd, 2 + count);
}

// Voorbeeld: 3 items vragen (speed, temp, battery)
uint8_t items[] = {0x01, 0x03, 0x04};
requestData(items, 3);  // Verstuurt: C3 03 01 03 04

// === AES-CTR (Kern) ===
bool encryptStep(uint8_t* key, uint32_t counter, uint8_t* data, uint8_t* nonce, uint8_t* out) {
    // Bouw counter-block (laatste 4 bytes van nonce + counter)
    uint32_t base_ctr = (nonce[12] << 24) | (nonce[13] << 16) | (nonce[14] << 8) | nonce[15];
    uint32_t next_ctr = base_ctr + counter;
    
    uint8_t block[16];
    memcpy(block, nonce, 12);
    block[12] = (next_ctr >> 24) & 0xFF;
    block[13] = (next_ctr >> 16) & 0xFF;
    block[14] = (next_ctr >> 8)  & 0xFF;
    block[15] =  next_ctr        & 0xFF;
    
    // AES-ECB encrypt
    uint8_t keystream[16];
    mbedtls_aes_context aes;
    mbedtls_aes_init(&aes);
    mbedtls_aes_setkey_enc(&aes, key, 128);
    mbedtls_aes_crypt_ecb(&aes, MBEDTLS_AES_ENCRYPT, block, keystream);
    mbedtls_aes_free(&aes);
    
    // XOR
    for (int i = 0; i < 16; i++) out[i] = keystream[i] ^ data[i];
    return true;
}
```

---

## 10. Debug-tips

**Als iets niet werkt:**
1. **Controleer `KEY0[15]` en `NONCE0[14]`** — moeten beide `0x5F` zijn. Print ze in je `setup()`.
2. **Vergelijk je `D0 11` met Wireshark** — de beste test is een nieuwe capture maken van de app en de bytes vergelijken.
3. **Zorg dat de fiets in "Pair" modus is** — druk op de fysieke knop op de fiets voordat je verbindt.
4. **Sluit de Klever-app af** — als de telefoon verbonden is, kan de ESP32 er niet bij.
5. **Let op de MTU** — zet `NimBLEDevice::setMTU(517)` en controleer met `getMTU()`.

---

## 11. Belangrijke Veiligheidswaarschuwing ⚠️

Dit protocol geeft je toegang tot de interne werking van een **e-bike**. Oneigenlijk gebruik kan leiden tot:

- **Gevaar voor jezelf en anderen** (motorschade, remfalen,accu-explosie bij verkeerde parameters).
- **Verlies van garantie** bij Klever.
- **Juridische gevolgen** (in de EU is het opvoeren van e-bikes illegaal; je fiets moet voldoen aan de EN 15194-norm).
- **Bricking van de fiets** (vooral bij DFU-commando's).

**Gebruik deze kennis alleen voor:**
- Eigen onderzoek naar je eigen fiets.
- Het uitlezen van data op je eigen ESP32.
- Het integreren van je fiets in je smarthome (mits alleen-lezen).

**Publiceer geen tokens of firmware-sleutels** op openbare forums. Deel alleen de protocol-structuur (zoals deze handleiding).

---

## 12. Versiegeschiedenis

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| 1.0 | 2026-12-06 | Eerste complete documentatie na succesvolle reverse engineering |

**Ontdekt door:** Jij + deze AI, met behulp van JADX, Ghidra, Wireshark, PyCharm en een ESP32-C3.

**Token-formaat:** Vast, 15 cijfers, opgeslagen in `PairTokenDao` op de telefoon.

**Sleutel-ontdekking:** `Framer.STDIN_REQUEST_FRAME_PREFIX = 0x5F` (niet 0x16 zoals de naam suggereert).