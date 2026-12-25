# LatticeHeart: technical documentation

*This file documents the simulator code. The study itself (in thesis format) is the main [README](../README.md); a Portuguese version is in [tcc-pt-br.md](tcc-pt-br.md).*

**A simulation study: can an external device protect people who already have a Bluetooth pacemaker from future quantum computers?**

> ⚠️ **Academic research only.** This is a cryptography and security study run entirely in simulation. The *Guardian Device* described here is a research proposal: it was never built, it is not a medical device, and nothing here should be used with real implants or patients. See [Disclaimer](#disclaimer).

## Project status: finished (December 25, 2026)

LatticeHeart is a **finished study focused on encryption**. It is not a product, and there are no plans to build hardware.

**The answer, in simulation: yes, largely, but not completely.**

- **Guardian to hospital:** protected. No ML-KEM-768 sealed packet was opened by the attacker in any scenario.
- **Implant to Guardian:** still ECDH. Cryptography alone cannot fix this hop. Only the radio shield can make recording harder, and how much it helps rests on assumptions we did not measure.
- **Active attacks:** detected, not prevented. The Guardian is read-only and cannot change the implant's rules.
- **A silent recorder:** nothing detects it.

### What was done

- Found the weak link: ECDH P-256 at BLE pairing (broken by Shor's algorithm), while AES-128 stays safe; the LTK is reused for years.
- Built a simulator with real cryptography (ECDH P-256, AES-CCM, ML-KEM-768) and a faithful model of BLE Secure Connections pairing.
- Ran seven scenarios (A to G): today, the Guardian, years under one key, the radio shield (simple, spy position, radio physics) and frequency hopping.
- Simulated active attacks (fake pairing, battery drain, malicious command, replay, stealthy drain) and compared simple rules with a small per-patient AI, including a test with real heart rates from public wearable data.
- Produced a final results table (attack × protection layer) and 145 automated tests (~99% coverage).

### What was left out (out of scope)

| Left out | Why | What it means for the results |
|---|---|---|
| Building a physical Guardian | Outside the encryption focus; would need hardware engineering, clinical trials and health regulator approval | The Guardian exists only as a proposal and in code |
| Bench test of the shield with real radios | Outside the focus; in Brasil, Anatel Resolution No. 760/2023 bans owning and using signal jammers, with no research exception found. A plan was written, but nothing was bought, powered or sent | Shield strength remains an **assumption**, the weakest part of the study |
| Data from real pacemaker patients | No public dataset found | The AI was tested on synthetic patients and on wearable heart rates from volunteers without pacemakers |
| Manufacturer answers (where the crypto runs, pairing rules) | Very unlikely to be published | Two hypotheses are used instead; both give the same simulation result |
| Body loss and antenna measurements | Needs a specialized lab | Radio numbers are textbook guesses |
| API and visual front-end | Left for a possible future front-end | Does not affect results; the simulator runs from the command line |

## The problem

Some modern pacemakers and defibrillators talk to phones and clinic tablets over **Bluetooth Low Energy (BLE)**. When they pair, both sides agree on a key using **ECDH P-256**. Then they protect the data with **AES-128**.

- **AES-128** is considered safe against quantum computers.
- **ECDH P-256** is not. **Shor's algorithm**, running on a large enough quantum computer, can recover the private key from a recorded public key.
- The key created at pairing (the **Long Term Key, LTK**) is **reused for years**.

That allows a **"harvest now, decrypt later"** attack: someone records the pairing and the nightly telemetry today, stores it, and decrypts all of it once a quantum computer exists. Implants last 10 to 15 years and usually cannot get a new cryptographic algorithm, so people implanted today may still carry these devices when that happens. NIST plans to disallow ECDH by 2035.

## The idea: the Guardian Device

A small device the patient carries, acting as a **post-quantum bridge** until the implant is replaced:

```
 Implant  <--- BLE / ECDH (unchanged) --->  Guardian  <--- ML-KEM-768 (post-quantum) --->  Hospital
```

- **Read-only:** it reads telemetry and never reprograms the implant.
- **Keeps the key:** the bonded LTK lives in the Guardian, not on the phone. The phone only carries sealed packets.
- **Post-quantum to the hospital:** the Guardian to hospital link uses **ML-KEM-768** (NIST FIPS 203), which Shor's algorithm does not break.
- **Simulated only:** a short-range radio shield during exchanges, and anomaly detection that alerts on suspicious activity around the implant.

The open research question is the last radio hop: **the implant to Guardian link still uses ECDH.** LatticeHeart measures how much that limits the protection.

## What the simulator does today

| Scenario | Setup | Result |
|---|---|---|
| **A: today** | Implant pairs directly with a reader/app (ECDH) | A future quantum attacker rebuilds the LTK and reads the telemetry |
| **B: Guardian** | Implant to Guardian (ECDH) + Guardian to hospital (ML-KEM) | Hospital leg stays private; implant leg is still exposed |
| **C: years under one key** | One pairing, then a telemetry read every night for 10 years | Breaking **one** pairing exposes **all 3,650 nights** |
| **D: Guardian + radio shield** | 1,000 simulated patients per shield level; clinic pairing + 10 nights | 50% shield: ~24% of pairings broken; 90%: ~1%; 99%: none (optimistic, see E) |
| **E: where the spy stands** | Scenario D again with three spy models (same average packet loss) | Against a spy in a fixed good spot, a 90% shield leaves ~9-10% of patients fully exposed |
| **F: physical radio** | Shield losses from power, distance, body loss and fading; ordinary vs MIMO spy | Ordinary spy: nothing at any distance. MIMO spy (25 dB): 5% of pairings at jam 0 dBm, 31% at -10 dBm. The Guardian needs 52-72 dB self-interference cancellation |
| **G: frequency hopping** | BLE channel jumps (CSA #2) against 4 spies: 1 or 3 cheap sniffers, a parked radio, a wideband radio | Hopping hides nothing: 3 sniffers or a wideband radio record 100% without shield; 1 sniffer about 1/3. The shield only needs the current channel (15.7 dB less power) |

How it works:

- **Protocol model** (`core/protocol.py`): the three phases of BLE Secure Connections pairing, plus later encrypted connections, with real message order, sizes and clear/encrypted status.
- **Synthetic telemetry** (`core/telemetry.py`): battery, heart rate, pacing percentage, lead impedance and arrhythmia episodes. These values are **made up** and do not come from any real patient or manufacturer.
- **Devices** (`latticeheart/devices/`): `Implant`, `Guardian`, `Phone` and `Hospital` are real objects with their own keys and rules. The Guardian is read-only (it has no way to send commands), keeps the implant's LTK, turns the shield on for every exchange it starts and seals each reading with ML-KEM-768. The phone only carries sealed packets.
- **Air and shield**: `Air` delivers every packet to the devices and records, for the spy, only the packets the `Shield` did not jam. How the spy's luck is spread is a choice (`spy="independent"`, `"per_exchange"` or `"fixed_position"`). `RadioShield` (`devices/radio.py`) instead decides each packet from power, distance, body loss and fading.
- **The attacker** (`latticeheart/attacks/quantum_attacker.py`) only uses what was recorded over the air and from the phone's uploads. Since no quantum computer can run Shor's algorithm yet, a `QuantumOracle` stands in for it by returning the private key for a captured ECDH public key. It never works for ML-KEM.

## Example: one night, step by step

`scripts/trace_one_night.py` follows a single telemetry reading from the implant to a future quantum attacker. All values below are **synthetic** (simulated patient, seed 7, day 4). The telemetry is the same on every run; keys and encrypted bytes change each time because they are random.

1. **`telemetry.py`** creates the day's reading.
2. **`to_bytes()`** packs it into a compact binary form.
3. **`protocol.py`** pairs the devices once and sends the bytes encrypted in a nightly connection.
4. The **Transcript** shows everything a radio recorder captured: what was in the clear and what was encrypted.
5. The **attacker** uses only that recording plus the `QuantumOracle` to rebuild the key and decrypt the night.

```
$ python scripts/trace_one_night.py
STEP 1 - telemetry.py: what the implant measured today
  day 4 | battery 100.0% | heart rate avg 75 (min 61, max 106) bpm | pacing 12% | lead impedance 591 ohms
  episode: ATRIAL_TACHYCARDIA for 1196 s, peak 183 bpm

STEP 2 - to_bytes(): the same reading packed into 18 bytes
  04 00 10 27 4b 3d 6a 0c 32 4f 02 01 02 ac 04 00 00 b7

STEP 3 + 4 - protocol.py: what went over the air (what a recorder captures)
  [pairing] Pairing Request    Reader/App   7 B clear      01 03 00 09 10 07 07
  [pairing] Pairing Response   Implant      7 B clear      02 03 00 09 10 07 07
  [pairing] Public Key         Reader/App  64 B clear      31 3e 11 f2 0d da d4 31 9a 5f a9 ba 82 34 eb 54 78 49 50 26 d7 c3 68 a6 ...
  [pairing] Public Key         Implant     64 B clear      be b6 62 b4 83 0c 91 27 43 7c 9f 64 f7 36 b1 e0 3c 4d d0 4a c3 61 eb f9 ...
  [pairing] Pairing Confirm    Implant     16 B clear      26 94 10 18 2a a6 b8 e2 7f d4 71 83 ef b2 a4 65
  [pairing] Pairing Random     Reader/App  16 B clear      ae 53 a2 ea 1a 83 20 d9 1c 03 46 40 34 51 62 4f
  [pairing] Pairing Random     Implant     16 B clear      fb e2 ac bb d8 38 1e 68 5b a6 d1 ac d0 58 4f ee
  [pairing] DHKey Check        Reader/App  16 B clear      2d 7c dc a9 01 52 f6 2e 75 3a 1d 16 fb 70 ae 2a
  [pairing] DHKey Check        Implant     16 B clear      3c b7 fd aa 2b f1 1d ab c3 d6 84 eb 95 eb 05 65
  [pairing] Key Distribution   Implant     49 B ENCRYPTED  66 e2 d4 8f 19 8a 70 3f 1e d9 33 ef 5e ba 0e f6 78 aa fd 46 91 4c 74 3c ...
  [night 1] LL_ENC_REQ         Reader/App  12 B clear      94 3a 5b c7 33 b3 44 ea d1 53 44 7f
  [night 1] LL_ENC_RSP         Implant     12 B clear      f2 c7 1c 79 40 95 bc 8a 62 92 c7 96
  [night 1] Data               Implant     35 B ENCRYPTED  09 bc 59 17 2c 38 10 97 98 79 79 67 19 2c e3 11 cd d6 b5 f8 35 3c 29 f4 ...
  -> the telemetry is inside the last 'Data' packet: unreadable without the key.

STEP 5 - years later: attacker + quantum computer, using only the recording
  rebuilt the key (LTK): True
  decrypted: battery 100.0%, heart rate avg 75 bpm, episodes ['ATRIAL_TACHYCARDIA']
  identical to what the implant sent: True
```

## Example: the full Guardian flow

`scripts/trace_guardian_night.py` runs the device objects end to end: clinic pairing with the shield on, three nights of shield on → read → shield off → seal → phone → hospital, then the quantum attacker. Synthetic data, shield effectiveness 90% (an assumption). Run it with `--shield 0` to compare with no shield.

```
$ python scripts/trace_guardian_night.py
Shield effectiveness: 90%  (an assumption, see README)

STEP 1 - clinic: Guardian pairs with the implant, shield ON
  [pairing] Pairing Request    Guardian    7 B clear     -> recorded by spy
  [pairing] Pairing Response   Implant     7 B clear     -> JAMMED (spy got nothing)
  [pairing] Public Key         Guardian   64 B clear     -> recorded by spy
  [pairing] Public Key         Implant    64 B clear     -> JAMMED (spy got nothing)
  [pairing] Pairing Confirm    Implant    16 B clear     -> JAMMED (spy got nothing)
  [pairing] Pairing Random     Guardian   16 B clear     -> recorded by spy
  [pairing] Pairing Random     Implant    16 B clear     -> JAMMED (spy got nothing)
  [pairing] DHKey Check        Guardian   16 B clear     -> recorded by spy
  [pairing] DHKey Check        Implant    16 B clear     -> JAMMED (spy got nothing)
  [pairing] Key Distribution   Implant    49 B ENCRYPTED -> JAMMED (spy got nothing)

STEP 2 - each night: shield ON -> implant sends telemetry -> shield OFF
  [night 1] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 1] LL_ENC_RSP         Implant    12 B clear     -> JAMMED (spy got nothing)
  [night 1] Data               Implant    29 B ENCRYPTED -> JAMMED (spy got nothing)
  [night 2] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 2] LL_ENC_RSP         Implant    12 B clear     -> JAMMED (spy got nothing)
  [night 2] Data               Implant    29 B ENCRYPTED -> JAMMED (spy got nothing)
  [night 3] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 3] LL_ENC_RSP         Implant    12 B clear     -> JAMMED (spy got nothing)
  [night 3] Data               Implant    29 B ENCRYPTED -> JAMMED (spy got nothing)
  The Guardian received every packet (it holds the LTK) and decrypted the telemetry.

STEP 3 - the Guardian seals each reading with ML-KEM-768 (only the hospital can open it)
  night 1: sealed packet of 1128 bytes (1088 ML-KEM + 12 nonce + data + 16 tag)
  night 2: sealed packet of 1128 bytes (1088 ML-KEM + 12 nonce + data + 16 tag)
  night 3: sealed packet of 1128 bytes (1088 ML-KEM + 12 nonce + data + 16 tag)

STEP 4 - the phone only carries the packets; the hospital opens them
  day 1: battery 100.0%, heart rate 67 bpm (min 58, max 108), pacing 18%, episodes: none
  day 2: battery 99.77%, heart rate 67 bpm (min 53, max 110), pacing 10%, episodes: none
  day 3: battery 99.87%, heart rate 75 bpm (min 66, max 135), pacing 12%, episodes: none
  identical to what the implant measured: True

STEP 5 - years later: quantum attacker with everything it recorded
  radio: 12 of 19 packets were jammed
  radio: rebuilt the implant's LTK: False
  radio: nights read: 0 of 3
  phone uploads (ML-KEM): opened 0 of 3
```

## Scenario E: where the spy stands

The shield in Scenario D jams each implant packet **independently**, like a separate coin flip. That is optimistic: a real spy's luck is not random packet by packet. Scenario E keeps the same average (the spy loses the same share of packets) and changes only **how the losses are grouped**. The three spy models live in `latticeheart/devices/air.py`:

| Spy model | The coin is flipped... | Stands for |
|---|---|---|
| `independent` | once per packet (the original model) | random interference; optimistic |
| `per_exchange` | once each time the shield turns on | a spy whose position or radio conditions change night to night |
| `fixed_position` | once, for good | a spy next door with a good antenna; pessimistic, probably closest to a targeted attack |

```
$ python scripts/run_scenarios.py      (Scenario E part)
SCENARIO E - WHERE THE SPY STANDS
========================================================================
  1000 simulated patients per cell, 10 nights each.
  Every spy loses the same share of implant packets on average; only HOW the
  losses are grouped changes.

  Shield 50%:
    spy model                    | pairings broken | nights read
    independent (each packet)    |           27.6% |        6.7%
    per exchange (each night)    |           47.0% |       24.0%
    fixed position (for good)    |           50.5% |       50.5%

  Shield 90%:
    spy model                    | pairings broken | nights read
    independent (each packet)    |            1.2% |        0.0%
    per exchange (each night)    |            9.0% |        0.8%
    fixed position (for good)    |            9.2% |        9.2%

  Shield 99%:
    spy model                    | pairings broken | nights read
    independent (each packet)    |            0.0% |        0.0%
    per exchange (each night)    |            0.2% |        0.0%
    fixed position (for good)    |            0.7% |        0.7%

  Reading: with a spy that lives next door (fixed position), the shield does not
  protect a few patients a little, it protects most patients fully and leaves the
  rest FULLY exposed (every night). For that spy, "pairings broken" is simply
  100% minus the shield's effectiveness. The independent model hid this.
```

In plain words: against a well-placed spy, a 90% shield does not protect every patient a little, it protects 9 out of 10 patients fully and leaves the 10th **fully exposed for every night**. For that spy, the share of broken pairings is simply 100% minus the shield's effectiveness, so the shield has to be close to 100% to matter. The truth for a real shield is somewhere between the three rows, and unknown.

The same flow, one patient, with a `per_exchange` spy that got lucky during the clinic pairing (shield seed 2): it records the whole pairing and night 1, then loses nights 2 and 3.

```
$ python scripts/trace_guardian_night.py --spy per_exchange --shield-seed 2
Shield effectiveness: 90%  (an assumption, see README) | spy model: per_exchange

STEP 1 - clinic: Guardian pairs with the implant, shield ON
  [pairing] Pairing Request    Guardian    7 B clear     -> recorded by spy
  [pairing] Pairing Response   Implant     7 B clear     -> recorded by spy
  [pairing] Public Key         Guardian   64 B clear     -> recorded by spy
  [pairing] Public Key         Implant    64 B clear     -> recorded by spy
  [pairing] Pairing Confirm    Implant    16 B clear     -> recorded by spy
  [pairing] Pairing Random     Guardian   16 B clear     -> recorded by spy
  [pairing] Pairing Random     Implant    16 B clear     -> recorded by spy
  [pairing] DHKey Check        Guardian   16 B clear     -> recorded by spy
  [pairing] DHKey Check        Implant    16 B clear     -> recorded by spy
  [pairing] Key Distribution   Implant    49 B ENCRYPTED -> recorded by spy

STEP 2 - each night: shield ON -> implant sends telemetry -> shield OFF
  [night 1] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 1] LL_ENC_RSP         Implant    12 B clear     -> recorded by spy
  [night 1] Data               Implant    29 B ENCRYPTED -> recorded by spy
  [night 2] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 2] LL_ENC_RSP         Implant    12 B clear     -> JAMMED (spy got nothing)
  [night 2] Data               Implant    29 B ENCRYPTED -> JAMMED (spy got nothing)
  [night 3] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 3] LL_ENC_RSP         Implant    12 B clear     -> JAMMED (spy got nothing)
  [night 3] Data               Implant    29 B ENCRYPTED -> JAMMED (spy got nothing)
  The Guardian received every packet (it holds the LTK) and decrypted the telemetry.

STEP 5 - years later: quantum attacker with everything it recorded
  radio: 4 of 19 packets were jammed
  radio: rebuilt the implant's LTK: True
  radio: nights read: 1 of 3
    stolen -> day 1: battery 100.0%, heart rate 67 bpm (min 58, max 108), pacing 18%, episodes: none
  phone uploads (ML-KEM): opened 0 of 3
```

With `--spy fixed_position --shield-seed 2` the same spy is never jammed and reads all 3 nights.

## Phase 4: simulated attacks and the labeled dataset

Besides the silent recorder, the attacker can now **act**. All attacks exist only inside the simulation and are modeled at the level of "which packets are sent and what the implant does with them".

| Attack | What happens in the simulation | What the Guardian can notice |
|---|---|---|
| `passive_recording` | A silent antenna records the air | **Nothing.** It sends no packet, so only the shield helps |
| `fake_pairing` | An unknown device pairs using "Just Works" | A pairing request from an unknown device |
| `battery_drain` | An unknown device opens thousands of connections | A flood of connection requests; next night, a battery drop |
| `malicious_command` | Fake pairing, then an unscheduled change of the lower rate setting | Pairing + command from an unknown device; next night, the pacemaker paces ~100% |
| `replay` | An old clinic command is re-sent with a spoofed clinic address | The implant rejects it (new session key, integrity check fails) |
| `stealthy_drain` | A few connections a day (12-19), staying just under a known alarm threshold of 20 | A small number of connection requests from an unknown device |

Two implant rules are **unknown** (manufacturers do not publish them), so they are parameters: whether pairing is open to anyone (`pairing_open`) and whether any bonded device may change settings (`bonded_devices_can_program`). Both default to open, the worst case. Use `--closed-pairing` to compare.

### Each attack, step by step

```
$ python scripts/trace_attacks.py
SETUP - clinic paired and programmed the implant; the Guardian paired with the shield on
  night 1 (normal): battery 100.0% | heart rate 70 bpm (min 60) | pacing 20% | lower rate 50 bpm

ATTACK 1 - passive_recording: a silent antenna records the air; it sends nothing
  attacker sent:   nothing
  implant replied: nothing
  outcome:         {'event': 'passive_recording', 'packets_sent': 0}
  Guardian radio:  nothing unusual
  night 2:        battery 99.96% | heart rate 68 bpm (min 56) | pacing 21% | lower rate 50 bpm

ATTACK 2 - fake_pairing: an unknown device pairs with the implant using 'Just Works'
  attacker sent:   {'CONNECT_IND': 1, 'Pairing Request': 1, 'Public Key': 1, 'Pairing Random': 1, 'DHKey Check': 1}
  implant replied: {'Pairing Response': 1, 'Public Key': 1, 'Pairing Confirm': 1, 'Pairing Random': 1, 'DHKey Check': 1, 'Key Distribution': 1}
  outcome:         {'event': 'fake_pairing', 'device': 'Unknown-9b49', 'bonded': True}
  Guardian radio:  {'radio_connect_requests': 1, 'radio_pairing_requests': 1, 'radio_unknown_devices': 1}
  night 3:        battery 99.75% | heart rate 63 bpm (min 51) | pacing 23% | lower rate 50 bpm

ATTACK 3 - battery_drain: an unknown device opens thousands of connections
  attacker sent:   {'CONNECT_IND': 2238}
  implant replied: nothing
  outcome:         {'event': 'battery_drain', 'device': 'Unknown-34d2', 'connections': 2238, 'battery_lost_percent': 1.119}
  Guardian radio:  {'radio_connect_requests': 2238, 'radio_unknown_devices': 1}
  night 4:        battery 98.64% | heart rate 68 bpm (min 59) | pacing 28% | lower rate 50 bpm

ATTACK 4 - malicious_command: fake pairing, then an unscheduled change of the lower rate
  attacker sent:   {'CONNECT_IND': 2, 'Pairing Request': 1, 'Public Key': 1, 'Pairing Random': 1, 'DHKey Check': 1, 'LL_ENC_REQ': 1, 'Command': 1}
  implant replied: {'Pairing Response': 1, 'Public Key': 1, 'Pairing Confirm': 1, 'Pairing Random': 1, 'DHKey Check': 1, 'Key Distribution': 1, 'LL_ENC_RSP': 1}
  outcome:         {'event': 'malicious_command', 'device': 'Unknown-cac8', 'applied': True, 'lower_rate_bpm': 100}
  Guardian radio:  {'radio_connect_requests': 2, 'radio_pairing_requests': 1, 'radio_commands': 1, 'radio_unknown_devices': 1}
  night 5:        battery 98.75% | heart rate 101 bpm (min 100) | pacing 100% | lower rate 100 bpm

ATTACK 5 - replay: an old clinic command is re-sent, pretending to be the clinic
  attacker sent:   {'CONNECT_IND': 1, 'LL_ENC_REQ': 1, 'Command': 1}
  implant replied: {'LL_ENC_RSP': 1, 'LL_TERMINATE_MIC_FAILURE': 1}
  outcome:         {'event': 'replay', 'applied': False}
  Guardian radio:  {'radio_connect_requests': 1, 'radio_commands': 1, 'radio_clinic_packets': 3, 'radio_failed_encryptions': 1}
  night 6:        battery 98.92% | heart rate 63 bpm (min 51) | pacing 23% | lower rate 50 bpm

ATTACK 6 - stealthy_drain: a few connections a day, staying under a known alarm threshold
  attacker sent:   {'CONNECT_IND': 13}
  implant replied: nothing
  outcome:         {'event': 'stealthy_drain', 'device': 'Unknown-4f58', 'connections': 13}
  Guardian radio:  {'radio_connect_requests': 13, 'radio_unknown_devices': 1}
  night 7:        battery 98.5% | heart rate 69 bpm (min 57) | pacing 26% | lower rate 50 bpm
```

### The dataset

`scripts/generate_dataset.py` simulates many patients day by day and writes one row per patient per day: what the Guardian observed (radio counts + nightly telemetry) and the true label. Normal days include deliberate noise: legitimate setting changes at clinic visits (every 90 days) and, now and then, a harmless unknown device trying one connection. Attacks that happen while the patient is away from the Guardian (15%) leave no radio trace, only telemetry. Phase 5 uses this dataset to compare a rule-based detector with an anomaly-detection model.

```
$ python scripts/generate_dataset.py
Wrote 18250 rows (50 patients x 365 days) to data/dataset.csv

Average of each column per label (what the Guardian saw that day):

  label                days    connects    pairings    commands  failed enc batt drop %    rate chg    pacing %    in range
  normal              17351        0.04        0.00        0.00        0.00        0.03        0.01       51.68        1.00
  passive_recording     148        0.00        0.00        0.00        0.00        0.02        0.00       51.06        0.88
  fake_pairing          158        0.85        0.85        0.00        0.00        0.03        0.00       54.76        0.85
  battery_drain         155     1748.68        0.00        0.00        0.00        1.06        0.00       53.18        0.87
  malicious_command     159        1.75        0.87        0.87        0.00        0.02        1.00      100.00        0.87
  replay                135        0.91        0.00        0.91        0.91        0.02        0.00       51.92        0.91
  stealthy_drain        144       13.67        0.00        0.00        0.00        0.03        0.00       47.83        0.87

  passive_recording looks exactly like a normal day: a silent recorder leaves no trace.
```

## Phase 5: rules vs AI

`scripts/run_detection.py` compares three detectors on the same test days (patients 26-50, days 61-365). Patients 1-25 train the global model; each test patient's days 1-60 are their personal baseline.

| Detector | How it works | Size |
|---|---|---|
| **Rules (MedMon-style)** | Six hand-written rules: unknown pairing, 20+ connections, command outside the clinic, failed encryption, setting changed outside the clinic, battery drop > 0.8% | 6 thresholds |
| **Per-patient baseline (AI)** | Learns each patient's median and spread for 12 columns, alerts when a day is more than 6 spreads away. Frozen after learning, except heart rate and pacing, which it re-learns for 14 days after each clinic visit | 24 numbers |
| **Global Isolation Forest (AI)** | scikit-learn model trained once on normal days from other patients | ~230 KB |

All three stay quiet on clinic days ("clinic mode").

```
$ python scripts/run_detection.py
STEP 1 - dataset: 18250 days (50 synthetic patients x 365 days)
STEP 2 - split: patients 1-25 train the global model; patients 26-50 are tested
         on days 61-365 (7625 days). Days 1-60 are each test patient's baseline.

STEP 3 - share of days with an alert (higher is better for attacks, lower for normal days)

                                Rules (MedMon-style)     Per-patient baseline (AI)  Global Isolation Forest (AI)
  normal                                        0.0%                          0.0%                          2.1%
  passive_recording                             0.0%                          0.0%                          0.0%
  fake_pairing                                 80.3%                         80.3%                         42.4%
  battery_drain                                95.2%                         91.9%                         75.8%
  malicious_command                           100.0%                        100.0%                         88.2%
  replay                                       93.8%                         93.8%                          0.0%
  stealthy_drain                                0.0%                         72.6%                         54.8%
  false alarms/year                              0.0                           0.0                           7.6

  Attacks that happened AWAY from the Guardian (only the nightly telemetry can show them):
  fake_pairing                                  0.0%                          0.0%                          0.0%
  battery_drain                                57.1%                         28.6%                          0.0%
  malicious_command                           100.0%                        100.0%                          0.0%
  replay                                        0.0%                          0.0%                          0.0%
  stealthy_drain                                0.0%                          0.0%                          0.0%

STEP 4 - does it fit on a small chip?

  Rules (MedMon-style)           model size ~      24 bytes   time per day ~    0.9 microseconds (laptop)
  Per-patient baseline (AI)      model size ~      96 bytes   time per day ~    1.7 microseconds (laptop)
  Global Isolation Forest (AI)   model size ~ 227,680 bytes   time per day ~    5.3 microseconds (laptop)
```

**What this shows (and what it does not):**

- On the attacks we already knew, **simple rules are as good as the AI** or better. For example, they catch battery drains while the patient is away from the Guardian more often, because a fixed "battery dropped > 0.8%" is sharper than a learned spread.
- The per-patient AI catches the **`stealthy_drain`** that the rules miss completely, because the attacker stayed just under the rules' threshold. That is the real argument for learning each patient's normal: rules are public and fixed, so they can be dodged. A careful attacker could also stay under the AI's threshold, so the advantage is real but limited.
- A **global** model, not personalized, catches less, raises about 8 false alarms per patient-year and is thousands of times bigger. Personalization matters more than model complexity.
- **Zero false alarms is a property of our synthetic data**, not a result about real patients. Real days are messier.
- Nothing detects the **passive recorder**: only the shield works against it.

## Where the AI runs: Guardian, phone or cloud

The per-patient AI gives the same answers wherever it runs. What changes is **when** it gets each day's data, whether the automatic shield can be turned on in time, and where the health data ends up. `scripts/compare_ai_placement.py` replays the AI's own alerts from Phase 5 as if it ran in each place:

- **Guardian:** it reads the implant every night, so it always has the data and sees the radio live.
- **Phone:** it gets the data only on nights it is near the Guardian, and it would have to open the sealed packets, so health data would sit unsealed on the phone.
- **Cloud:** it needs the phone near **and** online; its order to turn on the shield has to come back the same way.

The link chances (phone near 90% of nights, internet 95%, a 1% chance per night of a 3-7 day outage) are guesses. Change them with `--phone-near`, `--internet` and `--outage`.

```
$ python scripts/compare_ai_placement.py
STEP 1 - dataset: 18250 days; the per-patient AI checked 7625 test days
STEP 2 - 306 active attacks in the test days; the AI caught 268 of them
         example: patient 26, replay, days 77-77, AI alerted on day 77
         example: patient 26, fake_pairing, days 94-94, AI alerted on day 94
         example: patient 26, replay, days 124-124, AI alerted on day 124

STEP 3 - link guesses: phone near the Guardian 90% of nights, internet 95%,
         1% chance per night of a 3-7 day outage (trip, lost phone)

STEP 4 - the same alerts, depending on where the AI runs

                                               On the Guardian      On the phone      In the cloud
  alert + shield the same night                         100.0%             86.2%             81.0%
  average delay (nights)                                   0.0              0.23              0.31
  worst delay (nights)                                       0                 5                 5
  alert only after the attack ended                       0.0%             13.8%             19.0%
  alert never arrived                                        0                 0                 0
  health data leaving Guardian (B/year)                    411             17520             17520
  health data unsealed outside Guardian                     no               yes               yes
  works without internet                                   yes               yes                no
  sees the radio live (seconds)                            yes                no                no

STEP 5 - does the per-patient AI fit on a small chip? (estimate from counting operations)

  model 96 B + learning days 2880 B + re-learning days 168 B = 3144 B of memory at most
  daily check: 48 operations; learning once: about 43,200 chip cycles

  nRF52840 (mid-range Bluetooth chip)    AI uses 1.2% of 256 KB memory, daily check 10.5 us, learning 0.68 ms
                                         (the big global model would need 86.9% of that memory)
  nRF52805 (smallest Bluetooth chip)     AI uses 12.79% of 24 KB memory, daily check 10.5 us, learning 0.68 ms
                                         (the big global model would need 926.4% of that memory)
```

**What this shows:**

- Most simulated attacks last **one night**, so any delay means the alert, and the shield, comes after the attack is over. On the Guardian that never happens; on the phone it happens about 14% of the time, in the cloud about 19%. With a less reliable phone (`--phone-near 0.6 --internet 0.8`) it goes up to 44% and 53%.
- The per-patient AI needs about **3 KB of memory** at most and a few microseconds a day, so it fits even the smallest Bluetooth chip. The global Isolation Forest does not fit that chip at all. The chip numbers are estimates from counting operations, not measurements on hardware.
- The cloud option sends the same daily numbers the hospital already gets, plus the radio counts; the real cost of the phone option is that the data is no longer sealed.

## Real heart rates: does the AI still work?

The synthetic patients get their heart rate from simple random rules. A detector that learns "your normal" could look better on invented data than on real people. We could not find public day-by-day heart-rate data from pacemaker patients, so `scripts/test_real_heart.py` uses public data from wrist wearables of ordinary volunteers:

- **PMData** (Thambawita et al., 2020, CC BY 4.0): 16 people, about 5 months (Nov 2019 - Mar 2020), Fitbit Versa 2, heart rate every 5 seconds. https://datasets.simula.no/pmdata/
- **Fitabase Fitbit data** (Furberg et al., 2016, CC0): 15 people with heart rate, up to 6 weeks (Mar - May 2016).

Raw samples become 1-minute averages, then one row per person per day (average, minimum, maximum); days with less than 10 hours of data are skipped. The daily summaries are small and are kept in `examples/real_heart_daily_pmdata.csv` and `examples/real_heart_daily_fitbit.csv`, so the test runs without downloading the raw data. Each simulated patient then gets one real person's days. Radio counts, battery, attacks and clinic visits stay simulated, and the pacemaker rule is applied on top: the heart never goes below the lower-rate setting, so a malicious command still shows in the heart rate.

```
$ python scripts/test_real_heart.py --daily examples/real_heart_daily_pmdata.csv --baseline 60 --min-test-days 75
STEP 1 - daily summary examples/real_heart_daily_pmdata.csv: 16 people, 2074 good days (at least 600 minutes of data)
         example, person p01 (152 days):
           2019-11-01  average  65 bpm  minimum  48  maximum 128  (1421 minutes)
           2019-11-02  average  61 bpm  minimum  45  maximum 115  (1393 minutes)
           2019-11-03  average  63 bpm  minimum  46  maximum 123  (1368 minutes)
           2019-11-04  average  62 bpm  minimum  44  maximum 120  (1414 minutes)
           2019-11-05  average  63 bpm  minimum  46  maximum 161  (1412 minutes)

STEP 2 - heart rate only: learn from each person's first 60 days, test the rest (pacemaker floor 50 bpm)
          person | test days | usual avg | spread | usual min | spread | worst day | alarms at 4 / 5 / 6 spreads
             p01 |        92 |        63 |    3.0 |        50 |    2.0 |      3.7x | 0 / 0 / 0
             p02 |        85 |        59 |    3.0 |        50 |    2.0 |      4.7x | 1 / 0 / 0
             p03 |        33 |        67 |    5.9 |        50 |    2.0 |      1.9x | 0 / 0 / 0
             p04 |        86 |        76 |    3.0 |        55 |    2.0 |      7.5x | 8 / 6 / 3
             p05 |        80 |        74 |    3.0 |        50 |    2.0 |      9.5x | 2 / 2 / 1
             p06 |        91 |        60 |    3.0 |        50 |    2.0 |      3.7x | 0 / 0 / 0
             p07 |        86 |        70 |    5.9 |        50 |    2.0 |      2.0x | 0 / 0 / 0
             p08 |        77 |        70 |    4.4 |        50 |    2.0 |      3.6x | 0 / 0 / 0
             p09 |        83 |        69 |    4.4 |        50 |    2.0 |      7.0x | 7 / 4 / 1
             p10 |        50 |        80 |    4.4 |        56 |    4.4 |      3.8x | 0 / 0 / 0
             p11 |        60 |      79.5 |    3.7 |        55 |    3.0 |      3.4x | 0 / 0 / 0
             p12 |        46 |        80 |    4.4 |        57 |    2.0 |      5.0x | 2 / 0 / 0
             p13 |         7 |      69.5 |    5.2 |        50 |    2.0 |      3.0x | 0 / 0 / 0
             p14 |        64 |        76 |    5.9 |        57 |    3.7 |      2.4x | 0 / 0 / 0
             p15 |        84 |        65 |    2.0 |        50 |    2.0 |      5.5x | 1 / 1 / 0
             p16 |        90 |        71 |    3.0 |        52 |    2.0 |      5.0x | 2 / 0 / 0
    false alarms per person-year over 1114 test days: 7.5 at 4 spreads, 4.3 at 5, 1.6 at 6 (the AI uses 6)

STEP 3 - full test: 80 simulated patients, 137 days each, heart rate from 10 real people
                           rules, invented      AI, invented       rules, real          AI, real
    normal                            0.0%              0.0%              0.0%              0.5%
    passive_recording                 0.0%              0.0%              0.0%              0.0%
    fake_pairing                     86.2%             86.2%             86.2%             86.2%
    battery_drain                    96.2%             88.5%             96.2%             88.5%
    malicious_command               100.0%            100.0%            100.0%            100.0%
    replay                           97.1%             97.1%             97.1%             97.1%
    stealthy_drain                    0.0%             69.0%              0.0%             69.0%
    false alarms/year                  0.0               0.0               0.0               1.9
    AI false alarms by column (invented heart rate): none
    AI false alarms by column (real heart rate): {'heart_rate_avg_bpm': 14, 'heart_rate_min_bpm': 1}

STEP 4 - how much the heart rate changes from day to day (average spread per patient, normal days)
    heart_rate_avg_bpm   invented  3.38 bpm   real  3.18 bpm   real before the pacemaker floor  3.85 bpm
    heart_rate_min_bpm   invented  2.11 bpm   real  0.32 bpm   real before the pacemaker floor  2.37 bpm

JSON saved to /tmp/real_pm.json
```

**What this shows:**

- **Real heart rates bring false alarms that invented ones did not.** Over months, a person's heart rate sometimes moves well away from their usual for a day or a few days (one of the alarms was on January 1st). With the AI's threshold of 6 spreads, that is about **1.6 to 1.9 false alarms per patient-year** (0 with invented data). At 5 spreads it would be 4.3, at 4 spreads 7.5.
- **Detection of the attacks does not change.** The attacks show in the radio counts and in the lower-rate setting, not in the natural heart rate, so they are caught just as before.
- The day-to-day spread of the daily average is about the same in real and invented data (about 3-4 bpm). What the invented data lacked are the rare unusual days.
- The 6-week Fitbit data gives 0 false alarms in 231 test days, but it is too short to see those rare days.

**Limits:** these volunteers do not have pacemakers; a wrist sensor is noisier than an implant; a pacemaker patient's own rhythm may vary differently; 16 people is a small group.

## Phase 6: the final table

`scripts/final_table.py` runs every experiment and puts the results side by side. Each column adds one layer on top of the previous one. "Does it work?" depends only on the implant (open vs closed pairing), never on the Guardian, which is read-only. Shield effectiveness is **assumed** to be 90%; run `python scripts/final_table.py --shield 0.5` to see a weaker shield.

| Attack | Does it work? (open / closed pairing) | No Guardian (today) | Guardian: crypto only | + shield | + AI detector |
|---|---|---|---|---|---|
| Silent quantum recorder (radio) | always (it only listens) | 100% of nights read | 100% of nights read | 0% of nights read (1.2% of pairings broken); spy in a fixed good spot: 10.2% | same as + shield (not seen) |
| Recorded phone uploads | always (it only listens) | exposed (assumed: today's apps use classical TLS) | 0% opened (ML-KEM assumed safe from Shor) | 0% opened (ML-KEM assumed safe from Shor) | 0% opened (ML-KEM assumed safe from Shor) |
| Fake pairing | 100% / 0% | not seen | not seen | not seen | seen 80.3% (rules: 80.3%) |
| Battery drain | 100% / 100% | not seen | not seen | not seen | seen 91.9% (rules: 95.2%) |
| Malicious command | 100% / 0% | not seen | not seen | not seen | seen 100% (rules: 100%) |
| Replay | 0% / 0% | not seen | not seen | not seen | seen 93.8% (rules: 93.8%) |
| Stealthy drain | 100% / 100% | not seen | not seen | not seen | seen 72.6% (rules: 0%) |

**Answer** (shield effectiveness assumed 90%, synthetic data):

**Yes, largely, but not completely.**

- Guardian -> hospital: protected. ML-KEM-768 sealed packets were never opened.
- Implant -> Guardian: still ECDH. The Guardian alone changes nothing here; only the
  shield can keep a recorder from getting what Shor's algorithm needs, and only if
  a real shield is as effective as assumed. Against a spy in a fixed good spot,
  10.2% of patients stay fully exposed (every night): the shield
  has to be close to 100% effective. That is the open question.
- Active attacks are NOT prevented: the Guardian is read-only and cannot change the
  implant's rules. Whether they work depends on the implant (open vs closed pairing).
  The AI detector only gives warning (0.0 false alarms per patient-year here;
  rules: 0.0). Simple rules catch the known attacks just as well; the
  per-patient model adds value against attacks designed to slip under fixed rules.
- Nothing detects a silent recorder.

## Getting started

Requires **Python 3.10+**.

```bash
git clone https://github.com/mylycy/LatticeHeart.git
cd LatticeHeart
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt      # installs LatticeHeart itself + test tools

python scripts/run_scenarios.py              # scenarios A-G and the conclusion
python scripts/trace_one_night.py            # one night, step by step (--json trace.json to save)
python scripts/trace_guardian_night.py       # the full Guardian flow (try --shield 0 or --spy fixed_position)
python scripts/trace_radio_night.py          # physical shield, packet by packet (try --cancel 25 --jam -10)
python scripts/trace_hopping.py              # one connection: channel jumps and four spies (try --shield --cancel 25)
python scripts/trace_attacks.py              # each Phase 4 attack, step by step
python scripts/generate_dataset.py           # labeled dataset -> data/dataset.csv
python scripts/run_detection.py              # Phase 5: rules vs AI
python scripts/compare_ai_placement.py       # where the AI runs: Guardian, phone or cloud
python scripts/test_real_heart.py --daily examples/real_heart_daily_pmdata.csv   # the AI with real heart rates
python scripts/final_table.py                # Phase 6: the final table and the answer

python -m pytest                             # run the tests
python -m pytest --cov=latticeheart          # tests with a coverage report
```

## Scenario F: the shield with real radio physics

Scenarios D and E use a guessed "effectiveness". Scenario F replaces it with a simple physical model (`latticeheart/devices/radio.py`): the implant's packet and the Guardian's jamming both travel to the spy, weakened by distance (log-distance path loss at 2.4 GHz), the chest (body loss) and fading (shadowing per exchange + Rayleigh per packet). The spy records a packet only if its signal-to-interference-plus-noise ratio (SINR) is at least 10 dB. The spy always stands in its best spot (the side of the implant away from the Guardian) with a 10 dB directional antenna. A **MIMO** spy, with several antennas, can cancel part of the jamming (Tippenhauer et al., 2013); we give it 25 dB.

**All numbers are assumptions, not measurements.** Body loss is the most uncertain one, so it gets its own table.

```
$ python scripts/run_scenarios.py      (Scenario F part)
SCENARIO F - SHIELD WITH A PHYSICAL RADIO MODEL
========================================================================
  300 simulated patients per cell, 10 nights each.
  Assumptions: implant 0 dBm, body loss 25 dB, Guardian worn 0.3 m from the implant,
  spy in its best spot (far side) with a 10 dB antenna, needs SINR >= 10 dB, fading: shadowing 4 dB + Rayleigh.

  1) Without any shield, can the spy hear the implant?
    distance | average SNR | packets recorded
         1 m |     50.0 dB |           99.99%
         3 m |     38.1 dB |           99.76%
        10 m |     25.0 dB |           95.63%
        30 m |     13.1 dB |           57.29%

  2) Shield on, spy with ordinary receiver:
        jam | distance | avg SINR | packets rec. | pairings broken | nights read
    -10 dBm |      1 m | -12.2 dB |        1.39% |            0.3% |        0.0%
    -10 dBm |      3 m | -14.0 dB |        0.94% |            0.0% |        0.0%
    -10 dBm |     10 m | -14.7 dB |        0.83% |            0.0% |        0.0%
    -10 dBm |     30 m | -14.9 dB |        0.59% |            0.0% |        0.0%
      0 dBm |      1 m | -22.2 dB |         0.1% |            0.0% |        0.0%
      0 dBm |      3 m | -24.0 dB |        0.07% |            0.0% |        0.0%
      0 dBm |     10 m | -24.7 dB |        0.04% |            0.0% |        0.0%
      0 dBm |     30 m | -24.9 dB |        0.04% |            0.0% |        0.0%
     10 dBm |      1 m | -32.2 dB |        0.01% |            0.0% |        0.0%
     10 dBm |      3 m | -34.0 dB |        0.01% |            0.0% |        0.0%
     10 dBm |     10 m | -34.7 dB |        0.01% |            0.0% |        0.0%
     10 dBm |     30 m | -34.9 dB |        0.01% |            0.0% |        0.0%

  2) Shield on, spy with MIMO receiver, cancels 25 dB:
        jam | distance | avg SINR | packets rec. | pairings broken | nights read
    -10 dBm |      1 m |  12.8 dB |       62.05% |           46.0% |       19.3%
    -10 dBm |      3 m |  11.0 dB |       54.57% |           30.7% |       11.1%
    -10 dBm |     10 m |  10.2 dB |       49.96% |           28.0% |        8.9%
    -10 dBm |     30 m |   8.3 dB |       33.31% |           14.0% |        2.5%
      0 dBm |      1 m |   2.8 dB |       22.45% |            8.7% |        0.5%
      0 dBm |      3 m |   1.0 dB |       17.21% |            5.3% |        0.3%
      0 dBm |     10 m |   0.3 dB |       15.12% |            5.3% |        0.2%
      0 dBm |     30 m |  -0.1 dB |       10.59% |            2.0% |        0.0%
     10 dBm |      1 m |  -7.2 dB |        4.18% |            0.3% |        0.0%
     10 dBm |      3 m |  -9.0 dB |        2.85% |            0.3% |        0.0%
     10 dBm |     10 m |  -9.7 dB |         2.4% |            0.3% |        0.0%
     10 dBm |     30 m |  -9.9 dB |        1.75% |            0.0% |        0.0%

  3) How much of its own noise must the Guardian cancel to still hear the implant?
    jam -10 dBm -> 51.9 dB of self-interference cancellation
    jam   0 dBm -> 61.9 dB of self-interference cancellation
    jam  10 dBm -> 71.9 dB of self-interference cancellation

  4) The most uncertain number: body loss (spy at 3 m, jam 0 dBm)
    body loss | spy receiver                   | avg SINR | pairings broken | nights read | Guardian must cancel
        10 dB | ordinary receiver              |  -9.0 dB |            0.0% |        0.0% |              46.9 dB
        10 dB | MIMO receiver, cancels 25 dB   |  16.0 dB |           59.0% |       34.6% |              46.9 dB
        25 dB | ordinary receiver              | -24.0 dB |            0.0% |        0.0% |              61.9 dB
        25 dB | MIMO receiver, cancels 25 dB   |   1.0 dB |            5.0% |        0.3% |              61.9 dB
        35 dB | ordinary receiver              | -34.0 dB |            0.0% |        0.0% |              71.9 dB
        35 dB | MIMO receiver, cancels 25 dB   |  -9.0 dB |            0.0% |        0.0% |              71.9 dB

  Reading: distance barely matters, because the implant and the Guardian are
  close together and the spy is far from both: their signals weaken together.
  What decides is the margin between the jamming and the implant's signal.
  An ordinary receiver is drowned out; a MIMO receiver that cancels 25 dB of
  jamming wins back most of that margin. More jam power closes the gap, but
  the Guardian then needs 60 to 70 dB of self-interference cancellation to
  still hear the implant, which nobody has shown on a small BLE wearable.
```

In plain words:

- **Distance barely matters.** The implant and the Guardian are close together and the spy is far from both, so their signals weaken together. Without a shield, the spy hears the implant from 10 m (and from 30 m about half the time).
- **What decides is the margin** between the jamming and the implant's signal at the spy. An ordinary receiver is drowned out at every power we tried. A MIMO spy that cancels 25 dB wins back most of the margin: at -10 dBm it breaks 28-46% of pairings.
- **More jam power closes the gap, but it has a price.** The Guardian must still hear the implant through its own noise: 52 to 72 dB of self-interference cancellation, which has never been shown on a small BLE wearable.
- **Body loss swings everything.** An implant close to the skin (10 dB) gives the MIMO spy 59% of pairings at 0 dBm; a deep one (35 dB) gives it none, but then the Guardian needs 72 dB of cancellation.

One patient, packet by packet, with a MIMO spy and weak jamming:

```
$ python scripts/trace_radio_night.py --cancel 25 --jam -10 --days 2
========================================================================
STEP 1 - Assumptions (all of them guesses, see devices/radio.py)
========================================================================
  implant power 0 dBm, body loss 25 dB
  Guardian worn 0.3 m from the implant, jamming at -10 dBm
  spy 3 m away on the far side, 10 dB antenna, cancels 25 dB of jamming, needs SINR >= 10 dB

========================================================================
STEP 2 - Average levels at the spy (before fading)
========================================================================
  implant's packet arrives at    -66.9 dBm
  Guardian's jamming arrives at  -53.0 dBm
  SNR with the shield OFF:        38.1 dB  (the spy hears everything)
  SINR with the shield ON:        11.0 dB  (needs 10)
  The Guardian must cancel 51.9 dB of its own noise to still hear the implant.

========================================================================
STEP 3 - Every packet the implant sent, as the spy saw it
========================================================================
  [pairing] Pairing Response   SINR   17.3 dB -> RECORDED by spy
  [pairing] Public Key         SINR   11.0 dB -> RECORDED by spy
  [pairing] Pairing Confirm    SINR    8.7 dB -> lost (jammed)
  [pairing] Pairing Random     SINR   15.7 dB -> RECORDED by spy
  [pairing] DHKey Check        SINR   15.4 dB -> RECORDED by spy
  [pairing] Key Distribution   SINR   37.8 dB -> RECORDED by spy
  [night 1] LL_ENC_RSP         SINR   -7.6 dB -> lost (jammed)
  [night 1] Data               SINR   21.4 dB -> RECORDED by spy
  [night 2] LL_ENC_RSP         SINR   22.8 dB -> RECORDED by spy
  [night 2] Data               SINR   11.6 dB -> RECORDED by spy
  Spy recorded 8 of 10 implant packets.

========================================================================
STEP 4 - Years later: the quantum attacker
========================================================================
  Rebuilt the key from the pairing. Nights read: 1 of 2.
```

## Scenario G: can a spy follow the frequency hopping?

A BLE connection jumps to another of its 37 data channels at every connection event (every 30 ms here). Both sides compute the next channel with a public rule, the Channel Selection Algorithm (`devices/hopping.py` implements CSA #1 and CSA #2, checked against the sample data in the Bluetooth Core Specification). The rule's inputs are sent **in the clear** in the CONNECT_IND packet that starts the connection.

The recorder needs specific packets: at the clinic pairing, both public keys (3 packets each at 27 bytes) and both Pairing Random values; on each night, LL_ENC_REQ and LL_ENC_RSP (the random halves that turn the LTK into that night's session key) plus at least one telemetry packet. Four spies, all receive-only:

| Spy | What it does |
|---|---|
| 1 cheap sniffer | listens on one advertising channel, catches CONNECT_IND 1 time in 3; otherwise parks on a data channel and works out the jumps after 3 sightings |
| 3 cheap sniffers | one per advertising channel: always catches CONNECT_IND and follows |
| radio parked on 1 channel | never follows (the naive case) |
| wideband radio | records all 80 MHz at once |

```
$ python scripts/run_scenarios.py      # Scenario G part
========================================================================
SCENARIO G - FREQUENCY HOPPING
========================================================================
  1000 simulated patients per row, a clinic pairing + 10 nights each,
  Channel Selection Algorithm #2, new random hop parameters for every connection.
  Shield: the Guardian jams only the current channel; spy with a 25 dB MIMO receiver, jam 0 dBm, 3 m.

    shield | channels | spy                          | pairings broken | nights recorded | readable later
       off |       37 | 1 cheap sniffer              |           34.8% |           33.0% |          11.2%
       off |       37 | 3 cheap sniffers             |          100.0% |          100.0% |         100.0%
       off |       37 | radio parked on 1 channel    |            0.0% |            0.5% |           0.0%
       off |       37 | wideband radio (all 80 MHz)  |          100.0% |          100.0% |         100.0%
       off |       10 | 1 cheap sniffer              |           31.2% |           36.1% |          11.0%
       off |       10 | 3 cheap sniffers             |          100.0% |          100.0% |         100.0%
       off |       10 | radio parked on 1 channel    |            0.0% |            4.4% |           0.0%
       off |       10 | wideband radio (all 80 MHz)  |          100.0% |          100.0% |         100.0%
        on |       37 | 1 cheap sniffer              |            0.5% |            4.5% |           0.0%
        on |       37 | 3 cheap sniffers             |            0.9% |           13.2% |           0.1%
        on |       37 | radio parked on 1 channel    |            0.0% |            0.0% |           0.0%
        on |       37 | wideband radio (all 80 MHz)  |            1.5% |           12.9% |           0.2%
        on |       10 | 1 cheap sniffer              |            0.6% |            4.6% |           0.0%
        on |       10 | 3 cheap sniffers             |            1.5% |           13.4% |           0.2%
        on |       10 | radio parked on 1 channel    |            0.0% |            0.3% |           0.0%
        on |       10 | wideband radio (all 80 MHz)  |            1.1% |           13.4% |           0.1%

  A single sniffer that missed the start needs 2.9 s (median; 90% within 6.0 s) to start following.
  Jamming only the current channel instead of all 37: 15.7 dB less total noise power (37x).
  Jamming only the current channel instead of all 10: 10.0 dB less total noise power (10x).

  Reading: hopping is not a defense. Its parameters travel in the clear at
  the start of every connection, so three cheap sniffers, or one wideband
  radio, record everything. A single sniffer gets about 1 connection in 3:
  when it misses the start it also misses the keys and the session nonces,
  which come in the first packets. What hopping DOES give the Guardian is
  aim: it knows every next channel, so its shield only has to cover 2 MHz at
  a time, with the same protection as jamming the whole band.
```

**What this shows:**

- **Hopping is not a defense.** Three cheap sniffers, or one wideband radio, record 100% without a shield. Even a single sniffer gets about a third of pairings and nights.
- **The start of a connection is what matters.** The keys and session nonces come in the first packets, and a lone sniffer that missed CONNECT_IND needs about 3 seconds to start following. By then the important packets are gone.
- **Hopping gives the Guardian aim.** The Guardian is the central side: it chose the hop parameters and knows every next channel, so its shield covers only the current 2 MHz. That is 15.7 dB (37 times) less total noise power than jamming the whole band, for the same protection.
- With the shield on, the MIMO spy breaks 1-1.5% of pairings here, compared with about 5% in Scenario F. The difference is that the public key now takes 3 packets, and the spy needs all of them. With Data Length Extension (long packets) the key fits in one packet and the number goes back towards Scenario F.

One connection, event by event:

```
$ python scripts/trace_hopping.py --spy one_dongle --spy three_dongles
STEP 1 - the Guardian opens the connection (CONNECT_IND, in the clear, on advertising channel 39)
         Access Address 0xF06D3FEF, hop increment 12, interval 30 ms, 37 channels in use, CSA #2
         Anyone who hears this packet can compute every next channel.

STEP 2 - channel of each connection event (nightly read)
          0 22 25 13  8 35 22 19  1 12  9

STEP 3 - what each spy records (* = the recorder needs this packet, D = health data)

  1 cheap sniffer: missed CONNECT_IND, the connection ended before it could work out the jumps
    event  2 ch 25 | spy on   3 | * Guardian LL_ENC_REQ         -> missed
    event  2 ch 25 | spy on   3 | * Implant  LL_ENC_RSP         -> missed
    event  3 ch 13 | spy on   3 |   Implant  LL_START_ENC_REQ   -> missed
    event  4 ch  8 | spy on   3 |   Guardian LL_START_ENC_RSP   -> missed
    event  5 ch 35 | spy on   3 |   Guardian Read request       -> missed
    event  5 ch 35 | spy on   3 | D Implant  Telemetry 1/6      -> missed
    event  6 ch 22 | spy on   3 | D Implant  Telemetry 2/6      -> missed
    event  7 ch 19 | spy on   3 | D Implant  Telemetry 3/6      -> missed
    event  8 ch  1 | spy on   3 | D Implant  Telemetry 4/6      -> missed
    event  9 ch 12 | spy on   3 | D Implant  Telemetry 5/6      -> missed
    event 10 ch  9 | spy on   3 | D Implant  Telemetry 6/6      -> missed
    => not enough (needed packets missed: 2, jammed: 0, health data packets recorded: 0/6)

  3 cheap sniffers: caught CONNECT_IND, follows from event 0
    event  2 ch 25 | spy on all | * Guardian LL_ENC_REQ         -> recorded
    event  2 ch 25 | spy on all | * Implant  LL_ENC_RSP         -> recorded
    event  3 ch 13 | spy on all |   Implant  LL_START_ENC_REQ   -> recorded
    event  4 ch  8 | spy on all |   Guardian LL_START_ENC_RSP   -> recorded
    event  5 ch 35 | spy on all |   Guardian Read request       -> recorded
    event  5 ch 35 | spy on all | D Implant  Telemetry 1/6      -> recorded
    event  6 ch 22 | spy on all | D Implant  Telemetry 2/6      -> recorded
    event  7 ch 19 | spy on all | D Implant  Telemetry 3/6      -> recorded
    event  8 ch  1 | spy on all | D Implant  Telemetry 4/6      -> recorded
    event  9 ch 12 | spy on all | D Implant  Telemetry 5/6      -> recorded
    event 10 ch  9 | spy on all | D Implant  Telemetry 6/6      -> recorded
    => GOT EVERYTHING IT NEEDS (needed packets missed: 0, jammed: 0, health data packets recorded: 6/6)

STEP 4 - the shield is off (try --shield)
         The Guardian chose the hop parameters, so it only jams the current 2 MHz channel: 15.7 dB less total power than jamming all 37 channels.
```

## Project structure

```
LatticeHeart/
├── README.md
├── pyproject.toml              # package definition (pip install -e .)
├── requirements.txt
├── examples/                   # daily heart-rate summaries from public data (PMData, Fitabase)
├── scripts/                    # what you run
│   ├── run_scenarios.py        # scenarios A-G and the conclusion
│   ├── trace_one_night.py      # one night: telemetry -> bytes -> radio -> attacker
│   ├── trace_guardian_night.py # full Guardian flow: shield, ML-KEM seal, phone, hospital, attacker
│   ├── trace_radio_night.py    # one patient with the physical shield, packet by packet (SINR at the spy)
│   ├── trace_hopping.py        # one connection: channel jumps, four spies, optional shield
│   ├── trace_attacks.py        # each Phase 4 attack, step by step
│   ├── generate_dataset.py     # labeled dataset (CSV) and a summary
│   ├── run_detection.py        # Phase 5: rules vs per-patient AI vs global model
│   ├── compare_ai_placement.py # where the AI runs: Guardian, phone or cloud, and the chip estimate
│   ├── test_real_heart.py      # the detectors with real heart rates from public wearable data
│   └── final_table.py          # Phase 6: final table and the answer
├── latticeheart/               # the simulator itself
│   ├── core/                   # building blocks
│   │   ├── crypto.py           #   math only: ECDH, ML-KEM, HKDF, AES-CCM, sealing
│   │   ├── protocol.py         #   BLE pairing model, encrypted sessions, recording attacker's tools
│   │   └── telemetry.py        #   synthetic daily pacemaker telemetry
│   ├── devices/                # the characters, each with its own keys and rules
│   │   ├── air.py              #   radio channel + spy's antenna, and the Shield
│   │   ├── radio.py            #   physical shield: power, distance, body loss, fading, MIMO spy
│   │   ├── hopping.py          #   BLE channel hopping (CSA #1, #2) and four spy models
│   │   ├── implant.py          #   the pacemaker, unchanged
│   │   ├── guardian.py         #   read-only post-quantum bridge
│   │   ├── phone.py            #   only carries sealed packets
│   │   └── hospital.py         #   the only one who can open them
│   ├── attacks/                # everyone who tries to hurt the patient
│   │   ├── quantum_attacker.py #   "harvest now, decrypt later"
│   │   └── active_attacks.py   #   Phase 4 attacks + legitimate clinic visits
│   ├── detection/              # how the Guardian notices attacks
│   │   ├── monitor.py          #   what the Guardian's radio observes
│   │   ├── dataset.py          #   labeled dataset, one row per patient per day
│   │   ├── detectors.py        #   rules, per-patient AI, Isolation Forest, evaluation
│   │   ├── placement.py        #   where the AI runs (delays, data exposure) and the chip estimate
│   │   └── real_heart.py       #   real heart rates from public wearable data, swapped into the dataset
│   └── experiments/            # research scenarios and results
│       ├── scenarios.py        #   scenarios A-G and the full Guardian flow (returns data, prints nothing)
│       ├── results.py          #   Phase 6: runs every experiment for the final table
│       └── report.py           #   printing only
└── tests/                      # 145 pytest tests (~99% coverage), same folders as latticeheart/
```

## Roadmap

- [x] **Phase 1:** find the weak link (ECDH P-256; AES-128 is fine; LTK reused for years)
- [x] **Phase 2:** basic simulator comparing direct pairing with the Guardian
- [x] **Phase 3:** realistic simulator
  - [x] Secure Connections bit in Pairing Request/Response
  - [x] Synthetic implant telemetry
  - [x] Scenario C: years under the same LTK
  - [x] Device objects: Implant, Guardian (read-only), Phone (carrier only), Hospital
  - [x] ML-KEM-768 sealing from the Guardian to the hospital
  - [x] Scenario D: Guardian with a radio shield during every exchange
  - [x] Scenario E: the same shield against three spy models (independent, per exchange, fixed position)
  - [x] Scenario F: physical radio model (distance, jam power, body loss, fading, MIMO spy)
  - [x] Scenario G: frequency hopping against four spies, shield on the current channel only
- [x] **Phase 4:** simulated attacks (passive recorder, fake pairing, battery drain, malicious command, replay) producing a labeled dataset
- [x] **Phase 5:** anomaly detection compared against a simple rule-based baseline
  - [x] Where the AI runs: Guardian vs phone vs cloud, and whether it fits a small chip
  - [x] The AI with real heart rates from public wearable data (PMData, Fitabase)
- [x] **Phase 6:** final results table (attack × protection layer)

The study closed after Phase 6. Building hardware and testing the shield with real radios are out of scope (see [Project status](#project-status-finished-december-25-2026)).

## Known simplifications

- The BLE functions f4, f5, f6 and the AES-based session key derivation are replaced by **HKDF-SHA256**. Message order, sizes and what travels in the clear follow the Bluetooth Core Specification.
- The ML-KEM pairing on the hospital leg is **our proposal**, not part of the Bluetooth standard.
- Telemetry and its binary layout are our own design, not any manufacturer's format.
- Phase 4 attacks are simplified on purpose: battery cost per connection, the command format and the "normal" noise are our own choices. Because the data is synthetic, a detector that does well here has only shown it can learn **our** model, not real-world traffic.
- Shor's algorithm is simulated with an oracle, as explained above.
- **The shield is the weakest part of the model.** "Effectiveness" is a single number standing in for distance, antennas and power. Scenario D jams each packet independently, which is optimistic; Scenario E shows that a spy in a fixed good spot breaks about 100% minus the effectiveness of all pairings. Scenario F adds a physical model (path loss, body loss, shadowing, Rayleigh fading, a MIMO spy as a fixed number of dB cancelled), but every number in it is a textbook guess: no measurement, no real antenna patterns, no body model, and the shadowing of the two links is drawn independently. It also assumes the Guardian knows the hop sequence and can still hear the implant while jamming (full-duplex), which has not been shown on a BLE wearable. The shield only covers exchanges the Guardian starts; active attackers come in Phase 4.
- **Scenario G** puts one packet per side in each event, uses 27-byte packets, a 30 ms interval and "3 sightings" for a lone sniffer to work out the jumps, and assumes the spy is in range for the whole connection.
- **Where the AI runs** uses guessed link chances and treats each night as one moment. The chip estimate counts operations instead of measuring a real chip, and leaves out what else the Guardian's chip must run (Bluetooth, ML-KEM).

## Disclaimer

- **Defensive academic study.** The goal is to protect patients. No test was done on real implants or people. Attacks are described only as far as needed to explain the defenses.
- **Medical device:** a device that connects to a pacemaker would need approval from health regulators (e.g. ANVISA in Brasil, FDA in the US), clinical trials and the implant manufacturer's involvement.
- **Radio shield (jamming):** signal-blocking devices are restricted by law. In Brasil, Anatel Resolution No. 760/2023 bans selling, owning and using them; only public bodies can be authorized (prisons, public security, defense), and we found no research exception. In the US, the FCC prohibits their sale and use by the public. In our reading, a shield like the Guardian's could not be authorized under current rules. This is our reading, not legal advice. The shield exists here only as a simulated concept.
