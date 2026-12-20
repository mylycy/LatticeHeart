# LatticeHeart

**A simulation study: can an external device protect people who already have a Bluetooth pacemaker from future quantum computers?**

> ⚠️ **Academic research only.** This is a cryptography and security study run entirely in simulation. The *Guardian Device* described here is a research proposal: it was never built, it is not a medical device, and nothing here should be used with real implants or patients. See [Disclaimer](#disclaimer).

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
- **Planned:** a short-range radio shield during exchanges, and anomaly detection that alerts on suspicious activity around the implant.

The open research question is the last radio hop: **the implant to Guardian link still uses ECDH.** LatticeHeart measures how much that limits the protection.

## What the simulator does today

| Scenario | Setup | Result |
|---|---|---|
| **A: today** | Implant pairs directly with a reader/app (ECDH) | A future quantum attacker rebuilds the LTK and reads the telemetry |
| **B: Guardian** | Implant to Guardian (ECDH) + Guardian to hospital (ML-KEM) | Hospital leg stays private; implant leg is still exposed |
| **C: years under one key** | One pairing, then a telemetry read every night for 10 years | Breaking **one** pairing exposes **all 3,650 nights** |
| **D: Guardian + radio shield** | 1,000 simulated patients per shield level; clinic pairing + 10 nights | 50% shield: ~24% of pairings broken; 90%: ~1%; 99%: none (see caveats) |

How it works:

- **Protocol model** (`protocol.py`): the three phases of BLE Secure Connections pairing, plus later encrypted connections, with real message order, sizes and clear/encrypted status.
- **Synthetic telemetry** (`telemetry.py`): battery, heart rate, pacing percentage, lead impedance and arrhythmia episodes. These values are **made up** and do not come from any real patient or manufacturer.
- **Devices** (`devices.py`): `Implant`, `Guardian`, `Phone` and `Hospital` are real objects with their own keys and rules. The Guardian is read-only (it has no way to send commands), keeps the implant's LTK, turns the shield on for every exchange it starts and seals each reading with ML-KEM-768. The phone only carries sealed packets.
- **Air and shield**: `Air` delivers every packet to the devices and records, for the spy, only the packets the `Shield` did not jam.
- **The attacker** (`attacker.py`) only uses what was recorded over the air and from the phone's uploads. Since no quantum computer can run Shor's algorithm yet, a `QuantumOracle` stands in for it by returning the private key for a captured ECDH public key. It never works for ML-KEM.

## Example: one night, step by step

`trace_one_night.py` follows a single telemetry reading from the implant to a future quantum attacker. All values below are **synthetic** (simulated patient, seed 7, day 4). The telemetry is the same on every run; keys and encrypted bytes change each time because they are random.

1. **`telemetry.py`** creates the day's reading.
2. **`to_bytes()`** packs it into a compact binary form.
3. **`protocol.py`** pairs the devices once and sends the bytes encrypted in a nightly connection.
4. The **Transcript** shows everything a radio recorder captured: what was in the clear and what was encrypted.
5. The **attacker** uses only that recording plus the `QuantumOracle` to rebuild the key and decrypt the night.

```
$ python trace_one_night.py
STEP 1 - telemetry.py: what the implant measured today
  day 4 | battery 100.0% | heart rate avg 75 (min 61, max 106) bpm | pacing 12% | lead impedance 591 ohms
  episode: ATRIAL_TACHYCARDIA for 1196 s, peak 183 bpm

STEP 2 - to_bytes(): the same reading packed into 18 bytes
  04 00 10 27 4b 3d 6a 0c 32 4f 02 01 02 ac 04 00 00 b7

STEP 3 + 4 - protocol.py: what went over the air (what a recorder captures)
  [pairing] Pairing Request    Reader/App   7 B clear      01 03 00 09 10 07 07
  [pairing] Pairing Response   Implant      7 B clear      02 03 00 09 10 07 07
  [pairing] Public Key         Reader/App  64 B clear      b9 a9 aa 96 62 44 3e 82 e3 27 6f 67 f1 bb cb 0b 15 be da 62 49 7c 9e 37 ...
  [pairing] Public Key         Implant     64 B clear      ee 00 59 fa 2d ab c0 00 67 63 12 33 e1 f2 de 62 63 63 3c 86 93 55 87 70 ...
  [pairing] Pairing Confirm    Implant     16 B clear      d1 ed 12 a5 f5 24 5b 4a f5 da ef 13 e5 76 c9 4f
  [pairing] Pairing Random     Reader/App  16 B clear      fa 49 fa e8 2d 6d 6b 5e fe 5b 87 eb 45 a0 f8 b0
  [pairing] Pairing Random     Implant     16 B clear      01 4d a5 59 e1 31 4a 20 72 8f a0 1d 83 56 34 20
  [pairing] DHKey Check        Reader/App  16 B clear      fb d8 f4 21 63 a2 4f c8 fc 59 da fa ad be a6 ed
  [pairing] DHKey Check        Implant     16 B clear      a4 90 94 20 43 68 8e 3e 1b 95 1a 1a 99 e6 8c ac
  [pairing] Key Distribution   Implant     49 B ENCRYPTED  f6 cb a6 ad 99 31 53 6a b6 7f 8b a1 b3 cb 41 c1 fb 73 f4 94 a6 21 f9 f8 ...
  [night 1] LL_ENC_REQ         Reader/App  12 B clear      a0 c0 2a 39 ad 95 83 44 f7 64 06 24
  [night 1] LL_ENC_RSP         Implant     12 B clear      08 19 90 44 b5 8d 05 21 a8 10 c7 94
  [night 1] Data               Implant     35 B ENCRYPTED  a7 72 5e 81 6d 6d 69 15 e1 2a da 1a 09 13 27 3a 58 65 9a 71 c3 26 ab 90 ...
  -> the telemetry is inside the last 'Data' packet: unreadable without the key.

STEP 5 - years later: attacker + quantum computer, using only the recording
  rebuilt the key (LTK): True
  decrypted: battery 100.0%, heart rate avg 75 bpm, episodes ['ATRIAL_TACHYCARDIA']
  identical to what the implant sent: True
```

## Example: the full Guardian flow

`trace_guardian_night.py` runs the device objects end to end: clinic pairing with the shield on, three nights of shield on → read → shield off → seal → phone → hospital, then the quantum attacker. Synthetic data, shield effectiveness 90% (an assumption). Run it with `--shield 0` to compare with no shield.

```
$ python trace_guardian_night.py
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

## Phase 4: simulated attacks and the labeled dataset

Besides the silent recorder, the attacker can now **act**. All attacks exist only inside the simulation and are modeled at the level of "which packets are sent and what the implant does with them".

| Attack | What happens in the simulation | What the Guardian can notice |
|---|---|---|
| `passive_recording` | A silent antenna records the air | **Nothing.** It sends no packet, so only the shield helps |
| `fake_pairing` | An unknown device pairs using "Just Works" | A pairing request from an unknown device |
| `battery_drain` | An unknown device opens thousands of connections | A flood of connection requests; next night, a battery drop |
| `malicious_command` | Fake pairing, then an unscheduled change of the lower rate setting | Pairing + command from an unknown device; next night, the pacemaker paces ~100% |
| `replay` | An old clinic command is re-sent with a spoofed clinic address | The implant rejects it (new session key, integrity check fails) |

Two implant rules are **unknown** (manufacturers do not publish them), so they are parameters: whether pairing is open to anyone (`pairing_open`) and whether any bonded device may change settings (`bonded_devices_can_program`). Both default to open, the worst case. Use `--closed-pairing` to compare.

### Each attack, step by step

```
$ python trace_attacks.py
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
  night 6:        battery 98.53% | heart rate 69 bpm (min 57) | pacing 26% | lower rate 50 bpm
```

### The dataset

`generate_dataset.py` simulates many patients day by day and writes one row per patient per day: what the Guardian observed (radio counts + nightly telemetry) and the true label. Normal days include deliberate noise: legitimate setting changes at clinic visits (every 90 days) and, now and then, a harmless unknown device trying one connection. Attacks that happen while the patient is away from the Guardian (15%) leave no radio trace, only telemetry. This dataset is what Phase 5 will use to compare a rule-based detector with an anomaly-detection model.

```
$ python generate_dataset.py
Wrote 18250 rows (50 patients x 365 days) to data/dataset.csv

Average of each column per label (what the Guardian saw that day):

  label                days    connects    pairings    commands  failed enc batt drop %    rate chg    pacing %    in range
  normal              17345        0.04        0.00        0.00        0.00        0.03        0.01       59.43        1.00
  passive_recording     186        0.00        0.00        0.00        0.00        0.04        0.01       60.57        0.83
  fake_pairing          188        0.85        0.85        0.00        0.00        0.02        0.01       58.62        0.85
  battery_drain         171     1757.65        0.00        0.00        0.00        1.03        0.00       59.18        0.88
  malicious_command     185        1.75        0.88        0.88        0.00        0.03        1.00      100.00        0.88
  replay                175        0.92        0.00        0.92        0.92        0.01        0.00       61.03        0.92

  passive_recording looks exactly like a normal day: a silent recorder leaves no trace.
```

## Getting started

Requires **Python 3.10+**.

```bash
git clone https://github.com/mylycy/LatticeHeart.git
cd LatticeHeart
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python main.py        # run all scenarios and print the report
python trace_one_night.py            # follow one night step by step
python trace_one_night.py --json trace.json   # same, saved as JSON
python trace_guardian_night.py       # the full Guardian flow (try --shield 0)
python trace_attacks.py              # each Phase 4 attack, step by step
python generate_dataset.py           # labeled dataset -> data/dataset.csv
python -m pytest      # run the tests
```

## Project structure

```
LatticeHeart/
├── main.py                 # entry point: runs the scenarios and prints the report
├── trace_one_night.py      # one night, step by step: telemetry -> bytes -> radio -> attacker
├── trace_guardian_night.py # full Guardian flow: shield, ML-KEM seal, phone, hospital, attacker
├── trace_attacks.py        # each Phase 4 attack, step by step
├── generate_dataset.py     # writes the labeled dataset (CSV) and a summary
├── latticeheart/
│   ├── crypto.py           # math only: ECDH, ML-KEM, HKDF, AES-CCM
│   ├── protocol.py         # BLE pairing model, encrypted sessions, recording attacker
│   ├── telemetry.py        # synthetic daily pacemaker telemetry
│   ├── devices.py          # Implant, Guardian, Phone, Hospital, Air, Shield
│   ├── attacker.py         # the future quantum attacker (radio + phone uploads)
│   ├── attacks.py          # Phase 4 active attacks + legitimate clinic visits
│   ├── monitor.py          # what the Guardian's radio can observe
│   ├── dataset.py          # builds the labeled dataset, one row per patient per day
│   ├── scenarios.py        # scenarios A-D and the full Guardian flow (returns data, prints nothing)
│   └── report.py           # formatting and printing only
└── tests/                  # pytest tests
```

## Roadmap

- [x] **Phase 1:** find the weak link (ECDH P-256; AES-128 is fine; LTK reused for years)
- [x] **Phase 2:** basic simulator comparing direct pairing with the Guardian
- [ ] **Phase 3:** realistic simulator
  - [x] Secure Connections bit in Pairing Request/Response
  - [x] Synthetic implant telemetry
  - [x] Scenario C: years under the same LTK
  - [x] Device objects: Implant, Guardian (read-only), Phone (carrier only), Hospital
  - [x] ML-KEM-768 sealing from the Guardian to the hospital
  - [x] Scenario D: Guardian with a radio shield during every exchange
- [x] **Phase 4:** simulated attacks (passive recorder, fake pairing, battery drain, malicious command, replay) producing a labeled dataset
- [ ] **Phase 5:** anomaly detection compared against a simple rule-based baseline
- [ ] **Phase 6:** final results table (attack × protection layer)

## Known simplifications

- The BLE functions f4, f5, f6 and the AES-based session key derivation are replaced by **HKDF-SHA256**. Message order, sizes and what travels in the clear follow the Bluetooth Core Specification.
- The ML-KEM pairing on the hospital leg is **our proposal**, not part of the Bluetooth standard.
- Telemetry and its binary layout are our own design, not any manufacturer's format.
- Phase 4 attacks are simplified on purpose: battery cost per connection, the command format and the "normal" noise are our own choices. Because the data is synthetic, a detector that does well here has only shown it can learn **our** model, not real-world traffic.
- Shor's algorithm is simulated with an oracle, as explained above.
- **The shield is the weakest part of the model.** "Effectiveness" is a single number standing in for distance, antennas and power, and each packet is jammed independently, which is optimistic: a spy with a better position or a MIMO antenna would tend to capture all packets. It also assumes the Guardian knows the hop sequence and can still hear the implant while jamming (full-duplex), which has not been shown on a BLE wearable. The shield only covers exchanges the Guardian starts; active attackers come in Phase 4.

## Disclaimer

- **Defensive academic study.** The goal is to protect patients. No test was done on real implants or people. Attacks are described only as far as needed to explain the defenses.
- **Medical device:** a device that connects to a pacemaker would need approval from health regulators (e.g. ANVISA in Brasil, FDA in the US), clinical trials and the implant manufacturer's involvement.
- **Radio shield (jamming):** signal-blocking devices are restricted by law. In Brasil, Anatel only allows them in special cases (Anatel Resolution No. 760/2023); in the US, the FCC prohibits their sale and use by the public. The shield exists here only as a simulated concept.
