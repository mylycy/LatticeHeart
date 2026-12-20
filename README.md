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

`trace_one_night.py` follows a single telemetry reading from the implant to a future quantum attacker. All values below are **synthetic** (simulated patient, seed 7, day 21). The telemetry is the same on every run; keys and encrypted bytes change each time because they are random.

1. **`telemetry.py`** creates the day's reading.
2. **`to_bytes()`** packs it into a compact binary form.
3. **`protocol.py`** pairs the devices once and sends the bytes encrypted in a nightly connection.
4. The **Transcript** shows everything a radio recorder captured: what was in the clear and what was encrypted.
5. The **attacker** uses only that recording plus the `QuantumOracle` to rebuild the key and decrypt the night.

```
$ python trace_one_night.py
STEP 1 - telemetry.py: what the implant measured today
  day 21 | battery 99.23% | heart rate avg 70 (min 57, max 130) bpm | pacing 11% | lead impedance 614 ohms
  episode: HIGH_VENTRICULAR_RATE for 2199 s, peak 177 bpm

STEP 2 - to_bytes(): the same reading packed into 17 bytes
  15 00 c3 26 46 39 82 0b 66 02 01 04 97 08 00 00 b1

STEP 3 + 4 - protocol.py: what went over the air (what a recorder captures)
  [pairing] Pairing Request    Reader/App   7 B clear      01 03 00 09 10 07 07
  [pairing] Pairing Response   Implant      7 B clear      02 03 00 09 10 07 07
  [pairing] Public Key         Reader/App  64 B clear      13 f9 a4 80 cb 87 ca 60 68 bb 6e 01 68 49 c3 10 87 e8 6a bd c2 0a cc e3 ...
  [pairing] Public Key         Implant     64 B clear      34 26 51 04 25 ee d5 c9 04 f3 0c b6 e7 d1 03 94 a0 64 2c 04 35 4f 1d 8a ...
  [pairing] Pairing Confirm    Implant     16 B clear      6f 3a e4 76 e4 da d7 07 3c af 1c 9d 8c 37 7f d4
  [pairing] Pairing Random     Reader/App  16 B clear      c8 89 16 17 ce 1b 98 91 26 5a 06 b4 b2 0c c5 a8
  [pairing] Pairing Random     Implant     16 B clear      80 e8 5b b3 6b b3 b3 ce c9 38 b5 3d ae 42 0b 07
  [pairing] DHKey Check        Reader/App  16 B clear      69 b6 85 2e 5b af d9 a9 f5 25 42 15 27 c2 5f 44
  [pairing] DHKey Check        Implant     16 B clear      c5 0a 52 2a a4 43 bb d8 a2 5b aa 8d 9a a8 9b b8
  [pairing] Key Distribution   Implant     49 B ENCRYPTED  d6 fb d6 a4 3a a6 ce d4 b8 97 55 ee 07 2f 6f 26 66 06 ce 6a c8 ca a5 2e ...
  [night 1] LL_ENC_REQ         Reader/App  12 B clear      60 1e dc 68 6c 5e 1b 54 cb e1 92 6f
  [night 1] LL_ENC_RSP         Implant     12 B clear      cd 7e f8 f5 40 04 c0 3c 12 ca 7a 7d
  [night 1] Data               Implant     34 B ENCRYPTED  b7 67 66 64 b6 68 fe c3 fb 54 80 59 af 3f 56 0a 38 95 b2 fb bc 75 7c 9e ...
  -> the telemetry is inside the last 'Data' packet: unreadable without the key.

STEP 5 - years later: attacker + quantum computer, using only the recording
  rebuilt the key (LTK): True
  decrypted: battery 99.23%, heart rate avg 70 bpm, episodes ['HIGH_VENTRICULAR_RATE']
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
  [night 1] Data               Implant    28 B ENCRYPTED -> JAMMED (spy got nothing)
  [night 2] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 2] LL_ENC_RSP         Implant    12 B clear     -> JAMMED (spy got nothing)
  [night 2] Data               Implant    34 B ENCRYPTED -> JAMMED (spy got nothing)
  [night 3] LL_ENC_REQ         Guardian   12 B clear     -> recorded by spy
  [night 3] LL_ENC_RSP         Implant    12 B clear     -> JAMMED (spy got nothing)
  [night 3] Data               Implant    28 B ENCRYPTED -> JAMMED (spy got nothing)
  The Guardian received every packet (it holds the LTK) and decrypted the telemetry.

STEP 3 - the Guardian seals each reading with ML-KEM-768 (only the hospital can open it)
  night 1: sealed packet of 1127 bytes (1088 ML-KEM + 12 nonce + data + 16 tag)
  night 2: sealed packet of 1133 bytes (1088 ML-KEM + 12 nonce + data + 16 tag)
  night 3: sealed packet of 1127 bytes (1088 ML-KEM + 12 nonce + data + 16 tag)

STEP 4 - the phone only carries the packets; the hospital opens them
  day 1: battery 100.0%, heart rate 67 bpm (min 58, max 108), pacing 18%, episodes: none
  day 2: battery 100.0%, heart rate 69 bpm (min 58, max 101), pacing 17%, episodes: HIGH_VENTRICULAR_RATE 1722s peak 138bpm
  day 3: battery 99.65%, heart rate 75 bpm (min 64, max 125), pacing 19%, episodes: none
  identical to what the implant measured: True

STEP 5 - years later: quantum attacker with everything it recorded
  radio: 12 of 19 packets were jammed
  radio: rebuilt the implant's LTK: False
  radio: nights read: 0 of 3
  phone uploads (ML-KEM): opened 0 of 3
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
python -m pytest      # run the tests
```

## Project structure

```
LatticeHeart/
├── main.py                 # entry point: runs the scenarios and prints the report
├── trace_one_night.py      # one night, step by step: telemetry -> bytes -> radio -> attacker
├── trace_guardian_night.py # full Guardian flow: shield, ML-KEM seal, phone, hospital, attacker
├── latticeheart/
│   ├── crypto.py           # math only: ECDH, ML-KEM, HKDF, AES-CCM
│   ├── protocol.py         # BLE pairing model, encrypted sessions, recording attacker
│   ├── telemetry.py        # synthetic daily pacemaker telemetry
│   ├── devices.py          # Implant, Guardian, Phone, Hospital, Air, Shield
│   ├── attacker.py         # the future quantum attacker (radio + phone uploads)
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
- [ ] **Phase 4:** simulated attacks (passive recorder, fake pairing, battery drain, malicious command, replay) producing a labeled dataset
- [ ] **Phase 5:** anomaly detection compared against a simple rule-based baseline
- [ ] **Phase 6:** final results table (attack × protection layer)

## Known simplifications

- The BLE functions f4, f5, f6 and the AES-based session key derivation are replaced by **HKDF-SHA256**. Message order, sizes and what travels in the clear follow the Bluetooth Core Specification.
- The ML-KEM pairing on the hospital leg is **our proposal**, not part of the Bluetooth standard.
- Telemetry and its binary layout are our own design, not any manufacturer's format.
- Shor's algorithm is simulated with an oracle, as explained above.
- **The shield is the weakest part of the model.** "Effectiveness" is a single number standing in for distance, antennas and power, and each packet is jammed independently, which is optimistic: a spy with a better position or a MIMO antenna would tend to capture all packets. It also assumes the Guardian knows the hop sequence and can still hear the implant while jamming (full-duplex), which has not been shown on a BLE wearable. The shield only covers exchanges the Guardian starts; active attackers come in Phase 4.

## Disclaimer

- **Defensive academic study.** The goal is to protect patients. No test was done on real implants or people. Attacks are described only as far as needed to explain the defenses.
- **Medical device:** a device that connects to a pacemaker would need approval from health regulators (e.g. ANVISA in Brasil, FDA in the US), clinical trials and the implant manufacturer's involvement.
- **Radio shield (jamming):** signal-blocking devices are restricted by law. In Brasil, Anatel only allows them in special cases (Anatel Resolution No. 760/2023); in the US, the FCC prohibits their sale and use by the public. The shield exists here only as a simulated concept.
