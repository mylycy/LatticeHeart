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
  [pairing] Public Key         Reader/App  64 B clear      98 af da 3d 10 2e 86 7e 46 d1 12 de 2c 0d f4 d4 11 e9 6a 20 f3 1a 8c c8 ...
  [pairing] Public Key         Implant     64 B clear      2e 9b 56 ad 70 d2 db 30 42 65 9a 9d 7b 62 05 7e b6 b3 f5 8a 16 dc 19 f6 ...
  [pairing] Pairing Confirm    Implant     16 B clear      a6 f4 94 d1 f5 41 32 90 71 6c 4c b8 d4 51 2d fd
  [pairing] Pairing Random     Reader/App  16 B clear      10 a9 d3 15 c3 17 33 99 f1 61 73 54 1c 8f ec 98
  [pairing] Pairing Random     Implant     16 B clear      95 14 f7 d3 ba 11 4e 79 51 34 43 3e 77 be ec 01
  [pairing] DHKey Check        Reader/App  16 B clear      56 6a 1d f3 da f0 ad 5a 83 02 85 4d a3 4b c0 24
  [pairing] DHKey Check        Implant     16 B clear      34 1d 98 76 7c cf 39 a3 2e 78 e5 9d fa a9 95 0e
  [pairing] Key Distribution   Implant     49 B ENCRYPTED  00 62 5f 47 c3 d2 00 61 32 bd 0a 6a 23 3d 28 bd bf f5 12 e4 37 d1 78 34 ...
  [night 1] LL_ENC_REQ         Reader/App  12 B clear      5e 30 21 43 f2 df 49 5f 09 0f 20 d1
  [night 1] LL_ENC_RSP         Implant     12 B clear      43 6b f9 28 ff 40 24 bb d4 97 4f 61
  [night 1] Data               Implant     35 B ENCRYPTED  9b bf ed a2 d0 54 a8 2e e9 bf 32 68 49 0c c6 84 a7 f5 94 a3 8c 81 8d 4c ...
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
| `stealthy_drain` | A few connections a day (12-19), staying just under a known alarm threshold of 20 | A small number of connection requests from an unknown device |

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
  night 6:        battery 98.92% | heart rate 63 bpm (min 51) | pacing 23% | lower rate 50 bpm

ATTACK 6 - stealthy_drain: a few connections a day, staying under a known alarm threshold
  attacker sent:   {'CONNECT_IND': 13}
  implant replied: nothing
  outcome:         {'event': 'stealthy_drain', 'device': 'Unknown-4f58', 'connections': 13}
  Guardian radio:  {'radio_connect_requests': 13, 'radio_unknown_devices': 1}
  night 7:        battery 98.5% | heart rate 69 bpm (min 57) | pacing 26% | lower rate 50 bpm
```

### The dataset

`generate_dataset.py` simulates many patients day by day and writes one row per patient per day: what the Guardian observed (radio counts + nightly telemetry) and the true label. Normal days include deliberate noise: legitimate setting changes at clinic visits (every 90 days) and, now and then, a harmless unknown device trying one connection. Attacks that happen while the patient is away from the Guardian (15%) leave no radio trace, only telemetry. Phase 5 uses this dataset to compare a rule-based detector with an anomaly-detection model.

```
$ python generate_dataset.py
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

`run_detection.py` compares three detectors on the same test days (patients 26-50, days 61-365). Patients 1-25 train the global model; each test patient's days 1-60 are their personal baseline.

| Detector | How it works | Size |
|---|---|---|
| **Rules (MedMon-style)** | Six hand-written rules: unknown pairing, 20+ connections, command outside the clinic, failed encryption, setting changed outside the clinic, battery drop > 0.8% | 6 thresholds |
| **Per-patient baseline (AI)** | Learns each patient's median and spread for 12 columns, alerts when a day is more than 6 spreads away. Frozen after learning, except heart rate and pacing, which it re-learns for 14 days after each clinic visit | 24 numbers |
| **Global Isolation Forest (AI)** | scikit-learn model trained once on normal days from other patients | ~160 KB |

All three stay quiet on clinic days ("clinic mode").

```
$ python run_detection.py
STEP 1 - dataset: 18250 days (50 synthetic patients x 365 days)
STEP 2 - split: patients 1-25 train the global model; patients 26-50 are tested
         on days 61-365 (7625 days). Days 1-60 are each test patient's baseline.

STEP 3 - share of days with an alert (higher is better for attacks, lower for normal days)

                                Rules (MedMon-style)     Per-patient baseline (AI)  Global Isolation Forest (AI)
  normal                                        0.0%                          0.0%                          0.0%
  passive_recording                             0.0%                          0.0%                          0.0%
  fake_pairing                                 80.3%                         80.3%                          0.0%
  battery_drain                                95.2%                         91.9%                         40.3%
  malicious_command                           100.0%                        100.0%                         88.2%
  replay                                       93.8%                         93.8%                          2.1%
  stealthy_drain                                0.0%                         72.6%                          0.0%
  false alarms/year                              0.0                           0.0                           0.0

  Attacks that happened AWAY from the Guardian (only the nightly telemetry can show them):
  fake_pairing                                  0.0%                          0.0%                          0.0%
  battery_drain                                57.1%                         28.6%                          0.0%
  malicious_command                           100.0%                        100.0%                          0.0%
  replay                                        0.0%                          0.0%                          0.0%
  stealthy_drain                                0.0%                          0.0%                          0.0%

STEP 4 - does it fit on a small chip?

  Rules (MedMon-style)           model size ~      24 bytes   time per day ~    1.0 microseconds (laptop)
  Per-patient baseline (AI)      model size ~      96 bytes   time per day ~    1.7 microseconds (laptop)
  Global Isolation Forest (AI)   model size ~ 156,896 bytes   time per day ~    5.0 microseconds (laptop)
```

**What this shows (and what it does not):**

- On the attacks we already knew, **simple rules are as good as the AI** or better. For example, they catch battery drains while the patient is away from the Guardian more often, because a fixed "battery dropped > 0.8%" is sharper than a learned spread.
- The per-patient AI catches the **`stealthy_drain`** that the rules miss completely, because the attacker stayed just under the rules' threshold. That is the real argument for learning each patient's normal: rules are public and fixed, so they can be dodged. A careful attacker could also stay under the AI's threshold, so the advantage is real but limited.
- A **global** model, not personalized, does poorly and is far bigger. Personalization matters more than model complexity.
- **Zero false alarms is a property of our synthetic data**, not a result about real patients. Real days are messier.
- Nothing detects the **passive recorder**: only the shield works against it.

## Phase 6: the final table

`final_table.py` runs every experiment and puts the results side by side. Each column adds one layer on top of the previous one. "Does it work?" depends only on the implant (open vs closed pairing), never on the Guardian, which is read-only. Shield effectiveness is **assumed** to be 90%; run `python final_table.py --shield 0.5` to see a weaker shield.

| Attack | Does it work? (open / closed pairing) | No Guardian (today) | Guardian: crypto only | + shield | + AI detector |
|---|---|---|---|---|---|
| Silent quantum recorder (radio) | always (it only listens) | 100% of nights read | 100% of nights read | 0% of nights read (1.2% of pairings broken) | 0% of nights read (not seen) |
| Recorded phone uploads | always (it only listens) | exposed (assumed: today's apps use classical TLS) | 0% opened | 0% opened | 0% opened |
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
  a real shield is as effective as assumed. That is the open question.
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
pip install -r requirements.txt

python main.py        # run all scenarios and print the report
python trace_one_night.py            # follow one night step by step
python trace_one_night.py --json trace.json   # same, saved as JSON
python trace_guardian_night.py       # the full Guardian flow (try --shield 0)
python trace_attacks.py              # each Phase 4 attack, step by step
python generate_dataset.py           # labeled dataset -> data/dataset.csv
python run_detection.py              # Phase 5: rules vs AI
python final_table.py                # Phase 6: the final table and the answer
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
├── run_detection.py        # Phase 5: compares rules, per-patient AI and a global model
├── final_table.py          # Phase 6: final table (attack x protection layer) and the answer
├── latticeheart/
│   ├── crypto.py           # math only: ECDH, ML-KEM, HKDF, AES-CCM
│   ├── protocol.py         # BLE pairing model, encrypted sessions, recording attacker
│   ├── telemetry.py        # synthetic daily pacemaker telemetry
│   ├── devices.py          # Implant, Guardian, Phone, Hospital, Air, Shield
│   ├── attacker.py         # the future quantum attacker (radio + phone uploads)
│   ├── attacks.py          # Phase 4 active attacks + legitimate clinic visits
│   ├── monitor.py          # what the Guardian's radio can observe
│   ├── dataset.py          # builds the labeled dataset, one row per patient per day
│   ├── detection.py        # rule detector, per-patient baseline, Isolation Forest, evaluation
│   ├── results.py          # Phase 6: runs every experiment for the final table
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
- [x] **Phase 5:** anomaly detection compared against a simple rule-based baseline
- [x] **Phase 6:** final results table (attack × protection layer)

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
