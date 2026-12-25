# LatticeHeart

## Guardian Device: post-quantum protection for pacemakers that are already implanted

*A study in undergraduate thesis (TCC) format, final version. Author: Alexys. Version of December 25, 2026: the study is closed, with its focus on cryptography. Chapter 9 summarizes what we did, the answer and what was left out.*

> **Versão em português (PT-BR):** [docs/tcc-pt-br.md](docs/tcc-pt-br.md)
>
> **Code documentation** (package layout, scenario details, example outputs): [docs/TECHNICAL.md](docs/TECHNICAL.md)
>
> ⚠️ **Academic research only.** Everything here runs in simulation. The Guardian Device was never built, it is not a medical device, and nothing here should be used with real implants or patients. See the [Disclaimer](#disclaimer).

**Short answer:** an external device can protect people who already have a Bluetooth pacemaker **largely, but not completely**. The path to the hospital becomes safe against quantum computers; the last radio hop between the implant and the device still uses the old cryptography and depends on a radio shield whose real strength was not measured. See [chapter 9](#9-conclusion-what-we-did-and-what-was-left-out).

**Running the simulator:** `pip install -r requirements.txt`, then the scripts listed in [section 7.9](#79-how-to-reproduce-the-results).

## Contents

- [Glossary](#glossary)
- [1. Introduction](#1-introduction)
- [2. The problem](#2-the-problem)
- [3. Methodology](#3-methodology)
- [4. Hypotheses](#4-hypotheses)
- [5. Proposal: the Guardian Device](#5-proposal-the-guardian-device)
- [6. Threat model of the Guardian: what if someone attacks the guardian itself?](#6-threat-model-of-the-guardian-what-if-someone-attacks-the-guardian-itself)
- [7. Simulator results](#7-simulator-results)
- [8. Limitations](#8-limitations)
- [9. Conclusion: what we did and what was left out](#9-conclusion-what-we-did-and-what-was-left-out)
- [10. References](#10-references)
- [Disclaimer](#disclaimer)

# Glossary

*The study's technical terms, explained for people outside the field. Each term is also explained the first time it appears in the text.*

## Cryptography

- **Cryptography:** techniques for scrambling a message so that only someone with the right key can read it.
- **Key:** a very large secret number used to scramble and unscramble messages.
- **Encrypt / encrypted:** to scramble with a key. An encrypted packet looks like garbage to anyone without the key.
- **Public-key cryptography:** each device has a pair of keys. The **public key** can be shown to everyone, and the **private key** stays hidden. It lets two devices that have never met agree on a secret, even while talking in public.
- **ECDH P-256:** the public-key method Bluetooth uses for two devices to agree on a secret. "ECDH" is the name of the technique (based on elliptic curves) and "P-256" is the size of the curve. It is safe against today's computers, but not against a large quantum computer.
- **AES-128:** the method that scrambles the data after the devices have agreed on the key. It stays safe even against quantum computers.
- **LTK (Long Term Key):** the key that comes out of Bluetooth pairing and is stored. The implant uses the same LTK for years, in every conversation.
- **Session key:** a fresh key, derived from the LTK for each connection.
- **Nonce:** a number used only once, so that two identical messages never look identical once encrypted.
- **Integrity seal:** a tag attached to a message that shows whether anyone tampered with it on the way.
- **Post-quantum cryptography:** new methods designed to resist quantum computers.
- **ML-KEM (or ML-KEM-768):** the post-quantum method chosen by the US government for two devices to agree on a key. It does the same job as ECDH, but a quantum computer cannot break it. "768" is the security level. It is what the Guardian uses to talk to the hospital.
- **ML-DSA:** the post-quantum method for **digital signatures**, a proof that a file really came from whoever claims to have sent it. The Guardian uses it to check that an update to its own program is genuine.
- **FIPS 203 / FIPS 204:** the official US government documents that standardize ML-KEM and ML-DSA.
- **TLS:** the cryptography that protects websites and apps on the internet (the padlock in the browser). The common version used today also relies on methods a quantum computer would break.

## Quantum computing

- **Quantum computer:** a different kind of computer that uses effects of quantum physics. None exists yet that is large enough to break cryptography.
- **Qubit:** the unit of information in a quantum computer, like the bit in ordinary computers. The more qubits, the more powerful.
- **Shor's algorithm:** the recipe a large quantum computer would use to find the private key from the public key. It is what breaks ECDH.
- **"Harvest now, decrypt later":** recording encrypted conversations today and storing them, waiting for the day a quantum computer can open them.
- **Oracle (in the simulator):** since the quantum computer does not exist yet, the simulator uses a piece that "pretends" to be one: it receives a recorded ECDH public key and returns the private key. Against ML-KEM, the oracle never works.

## Bluetooth and radio

- **Channel:** a narrow band of frequencies, like a radio station. Bluetooth Low Energy has 40: 37 for data and 3 for starting connections.
- **Channel hopping:** Bluetooth switches channel every few milliseconds, following a public rule.
- **Bluetooth / BLE:** BLE stands for *Bluetooth Low Energy*, the low-power Bluetooth used by watches, earbuds and modern implants.
- **Pairing:** the first meeting of two Bluetooth devices, when they introduce themselves and agree on the key (the LTK).
- **Secure Connections:** the most secure Bluetooth pairing mode today, which uses ECDH P-256.
- **Packet:** a small piece of a message sent over the radio. A conversation is made of many packets.
- **Telemetry:** the data the implant sends about itself and about the heart (battery, heart rate, pacing, arrhythmia episodes).
- **MICS:** a radio band (402 to 405 MHz) reserved for medical implants. Many pacemakers use this band instead of Bluetooth.
- **Radio shield (jamming):** deliberately making radio noise to disrupt anyone trying to record. In this study, the Guardian makes this noise only during its own conversations with the implant.
- **Spy:** someone who records conversations over the air, with an antenna and a receiver.
- **dB (decibel):** a way to compare strengths. Every 10 dB more means 10 times stronger. 20 dB is 100 times, 30 dB is 1,000 times.
- **dBm:** a radio's power measured in dB. 0 dBm is 1 milliwatt (the typical power of ordinary Bluetooth), 10 dBm is 10 times that, −10 dBm is 10 times less.
- **Signal margin (SINR):** how much stronger the wanted signal is than the noise that arrives with it. The spy needs about 10 dB of margin to understand a packet.
- **Body loss:** how much the implant's signal weakens as it leaves the chest.
- **Fading:** natural variations in the strength of a radio signal, because it bounces off walls, people and furniture.
- **MIMO:** a receiver with several antennas, which can separate signals coming from different directions and so remove part of the shield's noise.
- **Cancelling its own noise (full-duplex):** a device's ability to listen while it is transmitting. The Guardian would need this to run the shield and hear the implant at the same time.

## Devices and programs

- **Firmware:** the program that runs inside a chip. In theory it can be updated.
- **Hardware:** the physical part, the chip's circuit. What is built into hardware does not change after manufacturing.
- **KB (kilobyte):** a unit of memory. 1 KB is about a thousand bytes; one byte holds one letter. The patient's AI uses about 3 KB.
- **Cloud:** a computer belonging to a clinic or company, reached over the internet, instead of a device the patient carries.
- **Guardian Device:** the external device proposed in this study, worn close to the body, which makes the secure bridge between the implant and the hospital.
- **Read-only:** the Guardian only reads data from the implant and never sends it commands.
- **Simulator (LatticeHeart):** the program written for this study, which imitates the implant, the Guardian, the phone, the hospital and the attackers inside the computer, without real radio.
- **Synthetic data:** data invented by the simulator, which imitates real data but does not come from any patient.

## Attacks and defense

- **Passive attack:** only listening and recording, without touching anything. It leaves no trace.
- **Active attack:** trying to talk to the implant: pairing a fake device, sending commands, draining the battery.
- **Replay:** recording a genuine message and sending it again later, as if it were new.
- **Battery drain:** making the implant waste energy by connecting to it many times.
- **Stealthy drain:** the same attack, but done slowly, just below the rules' limits, so it is not noticed.
- **Anomaly detection:** the AI that learns what is normal and warns when something departs from it (section 5.6, in [chapter 5](#5-proposal-the-guardian-device)).
- **Median:** the middle value of a list. The AI uses the median as each patient's "typical value".
- **Isolation Forest:** a kind of AI that separates what is unusual from what is common. In this study, it was the "global" AI, trained on many patients.
- **MedMon:** a security monitor for implants proposed in 2013 by researchers at Princeton, which uses fixed rules. It served as the comparison for our AI.
- **False alarm:** when the system warns of an attack that did not happen.

## Agencies and documents

- **NIST:** the US standards institute, which chooses the official cryptographic methods.
- **NIST IR 8547:** the NIST document that sets the end of ECDH: deprecated from 2031 and disallowed after 2035.
- **CNSA 2.0:** the US National Security Agency (NSA) schedule for replacing current cryptography with post-quantum cryptography.
- **CISA / ICSMA:** the US cybersecurity agency and its advisories about flaws in medical devices.
- **SweynTooth:** a set of flaws found in 2020 in Bluetooth chips from several manufacturers, which affected some implants.
- **Anatel:** the agency that regulates radio use in Brasil. It bans signal jammers, with exceptions only for public bodies.

# 1. Introduction

## 1.1 Context

The most modern pacemakers and implantable defibrillators talk over **Bluetooth Low Energy (BLE)**, the low-power Bluetooth, with the patient's phone and with the clinic's tablet. This brought comfort: the patient no longer needs a box next to the bed, and the doctor receives heart data remotely. But the change also brought into the body a kind of cryptography that the engineering of these devices had always avoided: **public-key** cryptography. In it, each device has one key that can be shown to everyone (the public key) and another that stays hidden (the private key), and that is how two devices that have never met agree on a secret. In Bluetooth, the method used is **ECDH P-256**, at **pairing** time, the first meeting between the implant and the phone.

ECDH is safe against today's computers. Against a large **quantum computer**, it is not. A quantum computer is a different kind of computer, based on quantum physics, and with a mathematical recipe called **Shor's algorithm** it could find the hidden key from the public key. This machine does not exist yet, but estimates of when it may arrive have become shorter in recent years, and the US government has already set the end of ECDH: deprecated from 2031 and disallowed after 2035 (NIST IR 8547, a document from the US standards institute).

## 1.2 Why this matters now

A pacemaker stays in the body for 10 to 15 years. A device implanted today will still be working when the quantum computer may arrive. And there is an attack that already starts today: **"harvest now, decrypt later"**. Someone records the Bluetooth conversation over the air now, stores it, and decrypts it years later, once they have access to a quantum computer. Since the implant uses the same key for years, a single recording of the pairing can open years of heart data.

New implants may one day leave the factory with **post-quantum cryptography**, that is, with new methods designed to resist the quantum computer. The problem is the patients who **already have** the implant, or who will receive one in the next few years. For them, replacing the device early would mean surgery with no medical need.

## 1.3 Objective

**General objective:** to propose and test the **Guardian Device**, an external device that protects patients who already have a Bluetooth implant, until the generator is replaced by a model with post-quantum cryptography.

**Specific objectives:**

1. Identify the weak link in these implants' cryptography against a quantum computer.
2. Gather what is known, and what is not known, about how manufacturers implement this cryptography.
3. Design the Guardian and its threat model, including attacks against the Guardian itself.
4. Test the proposal in a simulator, measuring what it protects and what it does **not** protect.

## 1.4 How the text is organized

- **Chapter 2** explains the problem: where the weak link is, how the "harvest now, decrypt later" attack works, who is affected and what the research question is.
- **Chapter 3** describes the methodology: literature review, research in public sources and the LatticeHeart simulator.
- **Chapter 4** presents the hypotheses about where the cryptography runs inside the implant and where the 5-to-8-year risk window comes from.
- **Chapter 5** describes the proposal: what the Guardian does, how one of its nights works and where artificial intelligence comes in.
- **Chapter 6** is the threat model: what happens if someone attacks the Guardian itself.
- **Chapter 7** presents the simulator results and the answer to the research question.
- **Chapter 8** covers the limitations, and **chapter 9** concludes: it summarizes what we did, the answer and what was left out of the study.
- **Chapter 10** lists the references, and the final **Disclaimer** explains that this is an academic study.

# 2. The problem

## 2.1 The weak link: Bluetooth pairing

When the implant and a reader (the phone app or the clinic tablet) connect for the first time, they **pair**. In the mode used today, called BLE Secure Connections (the most secure mode in current Bluetooth), pairing has three phases:

1. **Introduction:** each side says what it can do (Pairing Request and Pairing Response messages).
2. **Key agreement:** each side sends its 64-byte **public key** and both compute the same secret with **ECDH P-256**. From this calculation comes the **LTK** (Long Term Key), which is stored on both devices.
3. **Distribution:** with the LTK, the rest of the conversation is already encrypted (scrambled, readable only with the key).

After pairing, each connection uses the LTK to create a session key, and the data is encrypted with **AES-128**, the method that scrambles the data itself.

The weak spot is phase 2. Both public keys travel **in the clear** over the air, and Shor's algorithm, on a quantum computer, can recover the private key from a public key. With it, the attacker redoes the ECDH calculation, arrives at the same LTK and decrypts everything. **AES-128 stays safe**: Grover's algorithm, the best known quantum attack against it, only halves its strength, which still leaves a large margin. In other words, the problem is not the data cipher, it is **the way the key is agreed**.

## 2.2 "Harvest now, decrypt later"

The attack does not need to wait for the quantum computer to begin:

1. **Today:** the spy stays near the patient with a cheap radio and records the pairing and the following connections.
2. **Store:** they understand nothing yet. They just store it.
3. **Years from now:** with access to a quantum computer, they recover the key from the old recording.
4. **Result:** they read everything recorded under that key.

What makes this serious for implants is that **the same LTK is used for years**. In this study's simulator, one pairing followed by one reading per night for 10 years left **3,650 nights** exposed, and the attacker had to break **a single** pairing (chapter 7, Scenario C). One night of **telemetry** (the data the implant sends about itself and the heart) is only a few bytes, but it reveals battery, heart rhythm, pacing percentage and arrhythmia episodes.

## 2.3 The clock

- **When the quantum computer may arrive:** the Global Risk Institute's annual expert survey (7th edition, 2026) estimates a 28% to 49% chance that, within 10 years, a quantum computer able to break current cryptography will exist. Recent estimates of how many **qubits** (the unit of information of a quantum computer, like the bit in ordinary computers) would be needed to break a 256-bit elliptic curve have also dropped sharply (see chapter 4).
- **Official deadline:** NIST IR 8547 (2026) deprecates ECDH from 2031 and disallows it after 2035.
- **How long an implant lasts:** 5 to 15 years, depending on the model (Katz and Akiyama, 2007, and manufacturer information).

Putting these three together, implants placed up to the end of this decade should still be working when the risk becomes real. Chapter 4 details this calculation and arrives at a window of **5 to 8 years**, which is the time the Guardian needs to cover.

## 2.4 Who is affected

The problem exists only in implants that talk **Bluetooth** directly with the phone:

| Manufacturer | With Bluetooth (affected) | No Bluetooth in the implant |
|---|---|---|
| Medtronic | Azure pacemakers, Percepta, Serena and Solara CRT-Ps, Cobalt and Crome ICDs (BlueSync technology) | Older lines |
| Abbott | Some ICDs and CRT-Ds (Gallant, Entrant) and implantable cardiac monitors | Pacemakers such as Assurity, which use radio frequency and a bedside unit |
| Boston Scientific | Only the LUX-Dx monitor | Pacemakers (Accolade, Proponent, Essentio), in the MICS band |
| Biotronik | Not confirmed | The implant talks to a bedside unit, not to the phone |

Implants in the **MICS** band (402 to 405 MHz, a radio band reserved for medical implants) use their own protocols which, as far as is known, avoid public-key cryptography because of its energy cost. They have other security problems, but not this one. This study covers only the Bluetooth generation.

There are public signs that these implants use the **standard** Bluetooth stack (the common program that makes Bluetooth work), and not something of the manufacturer's own: Medtronic had to assess and respond to the SweynTooth flaws (2020), a set of defects found in Bluetooth chips from several manufacturers, and stated that its old protocol (Conexus) is not used in its Bluetooth devices.

## 2.5 The research gap

External devices to protect implants have been proposed before: the Cloaker (Denning, Fu and Kohno, 2008), IMDGuard (Xu et al., 2011), Amulet (Sorber et al., 2012), the radio shield by Gollakota et al. (2011) and MedMon (Zhang, Raghunathan and Jha, 2013), a monitor that watches the implant's radio and warns when it sees something odd. None of them was designed for the quantum computer. On the other side, the post-quantum chip for implants presented by MIT in 2026 only helps **new** devices. Nobody had brought the two together and asked whether an external guardian protects the implants **that are already in the body**.

## 2.6 Research question

> **Can people who already have an implant be protected by an external device, or does the last wireless hop, between the implant and the guardian, make that impossible?**

Both answers would be useful. A "yes, with conditions" gives a reference design. A "no" shows a limit and justifies an early-replacement policy for this class of devices. The answer found in the simulator is in chapter 7.

# 3. Methodology

The study combines research in public sources with tests in a simulator. Since manufacturers do not publish how their implants work inside, the simulator is the way to test the proposal fairly and repeatably.

## 3.1 Literature review

We brought together three lines of research that had never been crossed:

1. **External guardians for implants** (2008 to 2013): Cloaker, IMDGuard, Amulet, the shield by Gollakota and colleagues, and MedMon.
2. **The real state of cryptography in pacemakers:** security analysis papers, manufacturer bulletins and US government advisories.
3. **Post-quantum cryptography:** the standards from NIST, the US standards institute. These are **ML-KEM**, which does the same job as ECDH (agreeing on a key) but resists the quantum computer, and **ML-DSA**, which is used to sign files and prove who sent them. We also looked at the deadlines for abandoning ECDH.

## 3.2 Research in public sources

Manufacturer security bulletins (Medtronic, Abbott), advisories from CISA (the US cybersecurity agency, in its ICSMA advisories on medical devices), patents, academic papers and official deadline documents (NIST IR 8547 and CNSA 2.0, the US security agency's schedule for replacing cryptography). Each hypothesis in chapter 4 rests on at least one of these sources.

## 3.3 The LatticeHeart simulator

The simulator was written in Python and tests the proposal in seven scenarios and six attacks:

| Part | What it does |
|---|---|
| Protocol | BLE Secure Connections pairing (ECDH P-256) and the encrypted connections afterwards, with the real order, size and state (clear or encrypted) of each message |
| Devices | Implant, Guardian (read-only), phone (only carries) and hospital, each with its own keys and rules |
| Air and shield | The channel delivers everything to the devices and keeps, for the spy, only what the shield did not block |
| Quantum attacker | Since the quantum computer does not exist yet, an "oracle" pretends to be one: it receives a recorded ECDH public key and returns the secret key. It never works against ML-KEM |
| Synthetic patient | Battery, heart rate, pacing, impedance and arrhythmia episodes, all invented |
| Attacks and detection | Six active and passive attacks, a labeled dataset and three detectors (rules, per-patient AI, global AI) |

The scenarios are:

- **A (today):** the implant talks directly to the reader using ECDH.
- **B (Guardian):** ECDH between implant and Guardian, ML-KEM between Guardian and hospital.
- **C (years under the same key):** one pairing and one reading per night for 10 years.
- **D (Guardian with shield):** shield on during every exchange, at several shield strengths.
- **E (where the spy stands):** Scenario D with three spy models.
- **F (radio physics):** the shield with distance, power, body loss, natural signal variations and a spy with several antennas (MIMO), instead of an assumed effectiveness.
- **G (channel hopping):** Bluetooth switches channel all the time; four kinds of spy try to follow, with and without the shield.

## 3.4 Measurement

For each scenario we measured: how many bytes travel in the clear, whether the future attacker rebuilds the key, how many nights they read and how many hospital packets they open. For active attacks we measured whether the attack works and how often each detector raises an alarm, plus the size of each model.

## 3.5 Evaluation

The results are compared with the official deadlines (NIST 2035, CNSA 2.0) and organized in a final table of threat against protection layer (chapter 7).

## 3.6 How we dealt with missing information

Manufacturers do not publish how the chip works inside, and they are very unlikely to answer if asked. So the study's focus is **to ask the best possible questions and hypotheses**, always based on facts that exist and can be checked. In the simulator, what we do not know became a **parameter**: the shield's strength, whether the implant accepts pairing from any device and whether paired devices can program it. This way the results show what happens in each case, instead of depending on a guess. The study tests the proposal under both hypotheses of chapter 4 (see section 7.8).

## 3.7 Ethics

No test was done on real implants or on people. The attacks exist only inside the simulator and appear only as far as needed to explain the defenses (see the [Disclaimer](#disclaimer)).

# 4. Hypotheses

## 4.1 What we do not know (stated uncertainty)

To know whether a pacemaker can receive new cryptography, we need to know **where** its cryptography runs:

- **in hardware**, that is, built into the chip itself (it cannot be changed later), or
- **in firmware/software**, that is, in a program running on the chip (in theory it can be updated).

**Manufacturers do not disclose this, and no public source confirms it.** Nobody has published a teardown of a modern pacemaker showing the chip inside. The public teardowns that exist are of devices from the 1970s and 1980s.

So this study **works with theory**: instead of asserting an answer, it raises two hypotheses and shows that the proposal (the Guardian Device) makes sense under both.

### What the indirect clues show

Even without confirmation, there are public clues:

- **Ordinary Bluetooth chips split the work:** the part that encrypts the data (AES) is usually a ready-made circuit on the chip, and the handshake part (ECDH) is usually software.
- **Medtronic said** that the Bluetooth in its implants comes from "pre-made hardware components", and it was affected by SweynTooth (2020), a flaw in the *software* of chip vendors' Bluetooth stacks.
- **A Medtronic patent** (US12088634) describes cryptography done by a circuit that follows instructions stored in memory, that is, by software.
- **Implants have already received firmware updates** at the clinic to fix security: Abbott in 2017 and Medtronic in 2019 (on some models).

These clues make Hypothesis A somewhat more likely, but **they prove nothing**.

## 4.2 Hypothesis A: AES in the chip, handshake in firmware

- **AES** (which encrypts the data after pairing) runs in the Bluetooth chip's **hardware**. It stays safe against the quantum computer, so this is not a problem.
- The **handshake (ECDH)**, which is the vulnerable part, runs in **software/firmware**.
- **Consequence:** in theory, the firmware could be updated to replace ECDH with a post-quantum algorithm (such as ML-KEM, the replacement for ECDH chosen by the US government).

**But this update has costs nobody knows:**

| Cost | Why it is a concern |
|---|---|
| **Battery** | The implant's battery cannot be replaced without surgery. Post-quantum algorithms do more math and use more energy. |
| **Memory** | Post-quantum keys are much larger than ECDH keys. The implant may not have room. |
| **Processing** | The implant's processor is built to use very little energy. It may be too slow for this math. |
| **Risk** | Updating a device that was not designed for it, inside someone's body, can go wrong. An error in a pacemaker is a risk to life. |

One fact reinforces the doubt: in April 2026, MIT presented a chip **dedicated** to post-quantum cryptography for implants, 20 to 60 times more efficient than doing the same in software. In other words, even those designing from scratch needed special hardware.

## 4.3 Hypothesis B: all cryptography in hardware

- The cryptography, including the handshake, is **built into** the chip's hardware.
- **Consequence:** **no update is possible.** The implant will use ECDH until the end of its life, and it only goes away when the device is replaced.

## 4.4 What holds under both hypotheses: the Guardian is temporary

Under both hypotheses, the conclusion is the same:

- **Under Hypothesis B**, there is no other way out: without updates, only an external device can protect the patient.
- **Under Hypothesis A**, an update is possible in theory, but it has unknown cost and high risk. Until someone proves it is safe, the patient remains exposed.

So the **Guardian Device is a bridge, not a final solution.** It protects the patient during a window of **a few years (an estimated 5 to 8 years, explained in section 4.5)**, until the implant is replaced by a new model with post-quantum hardware from the factory.

```
Today                                 5 to 8 years from now
 |                                              |
 |  Old implant (ECDH) + Guardian Device        |  New implant with
 |  protecting the patient                      |  post-quantum hardware
 |----------------------------------------------|---------------------->
```

## 4.5 The risk window: where the 5 to 8 years come from

The estimate combines two pieces of information: **how long a pacemaker stays in the body** and **when a quantum computer able to break ECDH should exist**.

### How long a pacemaker lasts

- A pacemaker battery usually lasts **5 to 15 years**. Studies cite 7 to 12 years for single-chamber devices and 5 to 10 years for dual-chamber ones (Katz and Akiyama, 2007). Manufacturers state up to 12 to 14 years for current models.
- When the battery runs out, the doctor replaces the **generator** (the "little box" with the battery and the chip) in a simple surgery. At that point, the patient can receive a newer model. In other words, **replacing the generator is the natural way out of the problem**, and the Guardian only needs to cover the time until then.

### When the quantum computer should arrive

- **Expert survey (Global Risk Institute, 7th edition, April 2026):** the chance that, within 10 years, a quantum computer able to break current cryptography will exist is between **28% and 49%**. Within 15 years, between **51% and 70%**.
- **The cost is falling fast:** in March 2026, Google estimated that breaking a 256-bit elliptic curve (the same size as Bluetooth's ECDH P-256) would need fewer than **500,000 physical qubits**, in a few minutes. Another study (Cain et al., 2026) mentions about **10,000 qubits**, but taking months or years per key. None of these machines exists yet.
- **Google itself** set a **2029** deadline to migrate its systems to post-quantum cryptography.
- **Official US government deadline (NIST IR 8547, final version, October 2026):** ECDH becomes **deprecated from 2031** and **disallowed after December 31, 2035**.

So the study uses **2030 to 2035** as the period when the risk becomes real.

### Who will have access to the quantum computer

Even when they exist, these machines **will not be available to just anyone**, at least at first:

- On **December 15, 2026**, the US began requiring a license to export key parts for building large quantum computers (special refrigerators, chip design software, lasers). The stated reason is precisely to stop adversaries from breaking cryptography.
- Several other countries (such as the United Kingdom) have also restricted the export of quantum computers.

**What this means for the study:** at first, whoever has a quantum computer able to break ECDH will probably be **a government** or a very large group. This lowers the risk for the ordinary patient in the first years, but **does not remove it**: the "harvest now, decrypt later" attack lets an attacker record the conversation today and wait for access to become easier. That is why the Guardian (with the radio shield) makes sense **already now**, and not only once the quantum computer arrives.

### Putting the two together

The most recent implants, around 2030, may already leave the factory with post-quantum cryptography (this is **our assumption**: MIT presented a post-quantum chip for implants in 2026, but it is still a prototype and no manufacturer has announced such a pacemaker). The problem lies with **slightly older implants**, placed before that, which will keep working for years after the quantum computer arrives.

**Example:**

| Implant placed in | Battery lasts | Stays in the body until | If the quantum computer arrives in 2032, exposed for |
|---|---|---|---|
| 2024 | 12 years | 2036 | 4 years |
| 2026 | 12 years | 2038 | 6 years |
| 2028 | 12 years | 2040 | 8 years |

That is where the **5-to-8-year** window comes from: the time these implants keep working after the quantum computer arrives, until the generator is replaced. That is the period when the Guardian is needed.

*Note: the numbers in the table are an example to explain the logic, not a forecast.*

## 4.6 Why we work with questions, not with answers from manufacturers

Manufacturers are very unlikely to say where the cryptography in their implants runs. They usually treat this information as a commercial and security secret.

So the study's focus is **to ask the best possible questions**, even if the answer remains a hypothesis. Each question and each hypothesis rests on **facts that exist and can be checked**: manufacturer security bulletins, government advisories, patents, scientific papers and official deadlines. This way, even without the final answer, the study shows a well-founded path.

## 4.7 Summary

| | Hypothesis A | Hypothesis B |
|---|---|---|
| Where AES runs | Hardware | Hardware |
| Where the handshake (ECDH) runs | Firmware | Hardware |
| Can it be updated? | In theory yes, with unknown cost and risk | No |
| Role of the Guardian | Protection while the update is not proven safe | The only possible protection |
| Until when | Until the implant is replaced (5 to 8 years) | Until the implant is replaced (5 to 8 years) |

## Sources for this chapter

- Katz, D.; Akiyama, T. (2007). *Pacemaker Longevity: The World's Longest-Lasting VVI Pacemaker*. Annals of Noninvasive Electrocardiology, 12(3). https://pmc.ncbi.nlm.nih.gov/articles/PMC6931941
- Mosca, M.; Piani, M. (2026). *Quantum Threat Timeline Report*, 7th edition. Global Risk Institute / evolutionQ. Summary: https://yellow.com/news/bitcoin-quantum-break-risk-10-years
- Babbush, R.; Neven, H. (2026). *Safeguarding cryptocurrency by disclosing quantum vulnerabilities responsibly*. Google Research. https://research.google/blog/safeguarding-cryptocurrency-by-disclosing-quantum-vulnerabilities-responsibly/
- QuTech (2026). *What do new quantum resource estimates mean for encryption?* https://qutech.nl/2026/04/09/expert-commentary-what-do-new-quantum-resource-estimates-mean-for-encryption/
- NIST IR 8547 (final, 2026). Summary: https://quantumcomputingreport.com/nist-releases-final-ir-8547-establishing-definitive-post-quantum-cryptography-transition-timeline-and-deprecation-schedules/
- The Quantum Insider (Dec 14, 2026). *U.S. Restricts Exports of Critical Quantum Computing Technologies*. https://thequantuminsider.com/2026/12/14/u-s-restricts-exports-of-critical-quantum-computing-technologies/

# 5. Proposal: the Guardian Device

## 5.1 What it is

The Guardian is an external device, worn by the patient, that sits between the implant and the hospital. It does not touch the implant and needs no surgery. It is **temporary**: a bridge until the implant is replaced by a model with post-quantum cryptography inside (chapter 4, 5 to 8 years).

## 5.2 How it works: a secure translator

| Hop | How the Guardian talks | Why |
|---|---|---|
| Implant ↔ Guardian | Bluetooth with ECDH P-256 | It is the only way the implant understands |
| Guardian → phone → hospital | ML-KEM-768 (official standard FIPS 203): the post-quantum replacement for ECDH | Resistant to quantum computers |
| Guardian updates | Signed with ML-DSA (official standard FIPS 204): a post-quantum digital signature | Proves the software came from whoever should have sent it |

The Guardian keeps the implant's key (LTK). The phone only carries sealed packets it cannot open. This decision, and the rejected alternative of keeping the key on the phone, are explained in [chapter 6](#6-threat-model-of-the-guardian-what-if-someone-attacks-the-guardian-itself).

## 5.3 One night of the Guardian

1. **Shield on.** The Guardian starts making noise on the channel where the implant will talk.
2. **Reading.** The implant sends the night's telemetry (battery, rhythm, pacing, arrhythmia episodes). The Guardian receives all of it, because it knows the noise it makes itself.
3. **Shield off.** The shield never stays on after the exchange.
4. **Sealing.** The reading is sealed with ML-KEM-768 for the hospital: it goes into an "envelope" only the hospital's key opens. In the simulator, a 12-byte reading becomes a 1,128-byte packet.
5. **Delivery.** The phone carries the packet to the hospital, which opens it and receives exactly what the implant measured.

The first pairing with the Guardian is done **at the clinic, with the shield on**, so the new key has never been recorded by anyone.

## 5.4 Security rules

- **Read-only:** the Guardian never programs the implant or forwards commands. In the simulator, any attempt is refused, and an automated test guarantees it.
- **Fail-safe:** if the Guardian is stolen, runs out of battery or is hacked, the implant keeps working normally. The worst case is going back to the risk the patient already has today.
- **Shield with limits in hardware:** low power, short duration, automatic shutoff and clinic mode (details in chapter 6).

## 5.5 Where artificial intelligence comes in

The AI does **not** fix the cryptography and does **not** detect someone who only listens. It is a watchman in two layers:

1. **Radio:** who is trying to talk to the implant (pairings, connections, strange commands).
2. **Implant state:** changes outside that patient's normal in the telemetry (battery dropping fast, rhythm changed with no clinic visit).

In the simulator, the best option was a small personal AI (96 bytes) that learns each patient's normal. How it works is explained, without technical terms, in section 5.6. It tied with simple rules on known attacks and was the only one to catch an attack designed to slip past the rules (chapter 7). When the AI sees something, it warns the patient and the clinic. It does not stop the attack, because the Guardian cannot change the implant's rules.

## 5.6 The AI, explained without technical terms

### What kind of AI is it?

It is not a chat AI, like a chatbot. It is a very small AI, the kind that **learns what is normal** and warns when something departs from it. The technical name is **anomaly detection**. It fits on a small chip, because it stores only 96 bytes, less than a short text message.

### What does it look at?

Once a day, the Guardian notes 12 numbers about that day:

- **On the radio:** how many times someone tried to connect to the implant, how many pairing attempts there were, how many commands arrived, how many unknown devices appeared, how many connections failed the cryptography and how many were refused.
- **In the implant (from the night's reading):** how much the battery dropped, the average and minimum heart rate, the pacing percentage, whether the programmed rhythm changed and the lead impedance (a sign that the electrode is fine).

### How does it learn?

During the first **60 days** after pairing at the clinic, the AI only watches. For each of the 12 numbers, it stores two things: that person's **typical value** (the median, the middle value) and **how much it usually varies** from one day to the next. That is why it is **personal**: the normal of an 80-year-old patient is not the normal of a 30-year-old.

### How does it decide something is wrong?

Every day, it compares each number with the person's normal and asks: **"how many times the usual variation is this away from typical?"** If any number is **6 times** or more away, it raises the alarm and says which number it was.

Example: a patient usually has 3 connection attempts per day, varying by about 2 either way. One day there are 18. That is 7.5 times the usual variation away from typical, so it warns: "connections out of the ordinary". Five connections (1 times the variation) trigger nothing.

### Does it keep learning?

**No, and that is on purpose.** After the 60 days, what it learned is **frozen**. If it kept learning on its own, a patient attacker could slowly "teach" the AI, raising the attack little by little until it thought that was normal.

The only exception is the **clinic visit**. When the doctor changes a setting, heart rate and pacing really change. So for the 14 days after the visit, the AI ignores those three numbers and then relearns their new normal. Everything else stays frozen. On the day of the visit it is in **clinic mode**: it raises no alarm, because changes there are expected.

### What does it do when it sees something?

It **warns** the patient (on the phone) and the clinic. It **does not block** the attack, because the Guardian cannot send anything to the implant (it is read-only). Besides warning, an alarm **turns the radio shield on by itself** for a short time (decided on December 22, 2026). The exception is the clinic: there the Guardian is in **clinic mode**, and the AI only warns, so as not to get in the doctor's way.

### What can it not do?

- **It does not see someone who only listens.** A silent recorder changes none of the 12 numbers.
- **It does not fix the cryptography.** It only watches.
- **Far from the Guardian, it sees little.** If the attack happens out of the Guardian's radio range, only the night's reading is left.
- **It makes mistakes sometimes.** With real heart rates from volunteers (section 7.7), it gave about 2 false alarms per person per year, on days when the heart was quite different from normal with no attack at all.

### Why not a bigger AI?

We also tested a "global" AI, trained on the normal days of many patients (the technical name is **Isolation Forest**). It was **2,000 times larger**, caught fewer attacks and gave about 8 false alarms per patient per year. We also compared it with **fixed rules** written by hand, such as "20 or more connections in a day is an attack". The rules tied with the personal AI on known attacks, but caught nothing of an attack designed to stay just below the limit (the "stealthy drain"). The personal AI caught 72.6% of that attack, because for that person 16 connections in a day is already strange (chapter 7).

**In one sentence:** it is a small, personal AI that learns each patient's normal in the first 60 days, then freezes what it learned and warns when any of the day's numbers is very far from that normal.

## 5.7 Where the AI runs: on the Guardian, on the phone or in the cloud?

*Decided on December 23, 2026: the AI runs on the Guardian itself.*

The AI gives the same answers wherever it runs, because the math is the same. What changes is **when** it receives each day's data, whether the shield can be turned on in time and **where** the patient's health data ends up. "Cloud" means a computer belonging to the clinic or a company, reached over the internet.

### The data path

- **Guardian:** reads the implant every night, so it always has the data. It also listens to the radio live and notices at once a strange device trying to talk to the implant.
- **Phone:** receives the data only on nights when it is near the Guardian. Today it only carries closed packets to the hospital and cannot read them. For the AI to run on it, the phone would have to **open** those packets, and the health data would be left open on the phone.
- **Cloud:** needs the phone to be near the Guardian **and** online. The order to turn on the shield has to travel back, also through the phone.

### What the simulator showed

We took the alarms the per-patient AI raised on the attacks of chapter 7 and replayed them as if it ran in each place. For the phone and the internet we used **assumptions**: phone near the Guardian on 90% of nights, internet on 95%, and a 1% chance per night that the phone disappears for 3 to 7 days (travel, loss, broken phone). Of the 306 active attacks, the AI caught 268.

| | On the Guardian | On the phone | In the cloud |
|---|---|---|---|
| Alarm and shield on the same night | 100% | 86% | 81% |
| Alarm only after the attack was over | 0% | 14% | 19% |
| Longest delay | 0 nights | 5 nights | 5 nights |
| Health data leaving the Guardian per year | about 400 bytes (alarms only) | about 17,500 bytes, open on the phone | about 17,500 bytes, over the internet |
| Works without internet | yes | yes | no |
| Listens to the radio live | yes | no | no |

Almost all simulated attacks last **a single night**. So any delay means the alarm, and the shield, arrive when the attack is already over. With a less present phone (near on 60% of nights, internet on 80%), the alarm arrives late 44% of the time on the phone and 53% in the cloud. On the Guardian it stays at 0%.

### Does it fit on a small device?

Yes, with room to spare. Counting operations (this is an **estimate**, not a measurement on a real chip):

- **Memory:** at most about 3 KB (3,144 bytes), counting the AI itself (96 bytes), the 60 days stored while it learns and the 14 days stored for relearning after the clinic.
- **Work:** the daily check is 48 calculations, about 10 millionths of a second. All of the learning takes less than 1 millisecond.
- **On ordinary Bluetooth chips** (manufacturer Nordic Semiconductor): on the nRF52840, a mid-range chip with 256 KB of memory, the AI uses 1.2% of the memory. On the nRF52805, the smallest in the line, with 24 KB, it uses 13%. The larger global AI, tested in chapter 7, would not fit on that small chip: it would need 9 times its memory.

What weighs on the Guardian's chip is not the AI but the rest: Bluetooth and ML-KEM. So the Guardian will probably need a chip the size of the nRF52840 anyway.

### What each option gains and loses

- **On the Guardian (chosen):** alarm and shield on the same night, works without internet, listens to the radio live, and health data does not leave the device, only the alarms. It loses: updating the AI requires updating the Guardian's program, with a digital signature (ML-DSA, the "signature" that proves the update came from the maker).
- **On the phone:** more computing power, but it arrives late when the phone is far away and leaves health data open on the phone, which is a weak safe. This undoes one of the design rules (section 6.2: the phone only carries closed packets).
- **In the cloud:** allows comparing many patients and updating the AI without touching the Guardian. But it depends on the internet and arrives even later. The hospital already receives the telemetry every night, so the privacy loss is smaller than it seems: what leaves in addition are the radio counts.

### A possible combination

The AI that **decides** and turns on the shield stays on the Guardian. The hospital, which already receives the closed data every night, can run a **second check**, slower, looking at many patients together. If the Guardian is stolen or breaks, that check at the hospital still sees something. This combination was not simulated.

### Limits of this comparison

The chances of the phone being near and online are assumptions. Each night is treated as a single moment, without counting minutes. The chip estimate counts operations instead of measuring a real chip.

## 5.8 What is new in this proposal

External guardians have been proposed before (Cloaker 2008, IMDGuard 2011, Amulet 2012), as have radio shields (Gollakota and colleagues, 2011) and anomaly detection for implants (MedMon, 2013). What is new here is:

- the reason: the post-quantum transition and the "harvest now, decrypt later" attack;
- the combination of ML-KEM, shield and AI in a temporary device;
- the per-patient AI, small enough for a low-power chip (about 3 KB of memory, section 5.7);
- the results measured in simulation, including where the proposal does **not** work.

# 6. Threat model of the Guardian: what if someone attacks the guardian itself?

## 6.1 Why this chapter exists

The Guardian is the **heart** of the proposal. It does three things in one device:

1. **Post-quantum bridge:** it talks to the implant over Bluetooth, the old way (ECDH), and to the hospital the new way, which resists the quantum computer (ML-KEM).
2. **Radio shield:** it deliberately makes radio noise (*jamming*) around the implant during each exchange, so nobody can record it.
3. **AI watchman:** it notices strange devices nearby and suspicious changes in the implant.

But a device that protects also becomes a **target**. And the Guardian lives **outside the body**: it can be stolen, lost, opened, connected to the internet and updated. So the question of this chapter is:

> **Can the Guardian be hacked? Through where? And what happens to the patient if it is?**

**Short answer:** yes, the Guardian is **easier to attack** than the implant. It has more code, more connections, and anyone can get their hands on it. The project's goal is not to make an unhackable Guardian (no such thing exists). The goal is that, **if it is hacked, the damage is small**: the patient's heart keeps beating normally and the attacker gains as little as possible.

### What a "threat model" is

It is an organized list that answers four questions:

1. **What are we protecting?** (the "treasures")
2. **Who can attack, and with what resources?**
3. **Where can it be attacked?** (the "attack surfaces")
4. **What do we do to prevent or reduce the damage?** (the "defenses")

## 6.2 What we are protecting (the treasures)

| Treasure | Why it matters | Where it lives |
|---|---|---|
| **The pacemaker working** | It is the patient's life. Nothing may interfere with pacing the heart. | Inside the implant. The Guardian **does not control** it. |
| **The Bluetooth key with the implant (LTK)** | Whoever has this key reads everything the implant sends, including old recordings, **without needing a quantum computer**. | Inside the Guardian. **It is the Guardian's most valuable treasure.** |
| **The Guardian's keys with the hospital** (ML-KEM, to seal packets, and ML-DSA, to sign) | Whoever has these keys can impersonate the Guardian or the hospital. | Inside the Guardian and on the hospital's server. |
| **The health data** | Heart rate, arrhythmia episodes, battery. Sensitive personal data, protected by the LGPD (Brasil's data protection law). | On the Guardian (briefly) and at the hospital. |
| **The implant's battery** | If it runs out early, the patient needs surgery to replace the generator. | Inside the implant. |
| **Availability of monitoring** | If the data does not reach the hospital, a heart problem may go unnoticed. | The Guardian → phone → hospital path. |

Note one important thing: **the LTK now lives in the Guardian.** Before, it lived on the patient's phone. This means the Guardian does not create this risk, it **moves the risk**. If the Guardian keeps the key better than an ordinary phone does, the patient comes out ahead.

### Design decision: why the key does not stay on the phone

*Decided on December 20, 2026.*

The LTK always stays with **whoever talks directly to the implant over Bluetooth**. Keeping the key on the phone means the phone keeps talking to the implant, and the Guardian is left out of the conversation. We chose **not** to do this for three reasons:

1. **The shield would be much worse.** Bluetooth hops among 40 channels. When the Guardian is the one talking to the implant, it knows which channel each message will be on and makes noise only on that channel, at that moment (see 6.6). If the phone were talking, the Guardian would not know the channel and would have to block the whole 2.4 GHz band (the radio band of Bluetooth and Wi-Fi). That uses much more battery, disrupts Wi-Fi and other people's medical devices, and would be even harder to get approved by Anatel or the FCC (the US equivalent of Anatel).
2. **The phone is a worse safe.** It has dozens of apps, is always online, can catch malware, gets lost often, and its system is controlled by another company (Google or Apple), not by the project. The Guardian is a simple device made only for this, with a security chip (*secure element*, the same kind of chip that protects the keys in bank cards).
3. **The AI would see less.** Outside the conversation, the Guardian would only "overhear" the radio and would not read the implant's data directly. Layer 2 of the AI (the implant watchman: battery, settings, heart rate) would depend on the phone.

**Alternative considered and rejected: the "simplified Guardian".** The phone would keep the key and do ML-KEM with the hospital (an app can do that), and the Guardian would be just shield + AI. It would be cheaper and easier to build, but would have a weaker shield and the key in a less secure place. It is recorded as an option for comparison in the study.

**The phone's role in the project:** only a **mail carrier**. It takes to the hospital the packet the Guardian already sealed with ML-KEM, without being able to open it (see 6.5.4).

## 6.3 Who can attack

| Attacker | What they have | What they want |
|---|---|---|
| **Curious person / ordinary thief** | Picks up a lost or stolen Guardian. Little technical knowledge. | Resell the device, snoop. |
| **Hacker with equipment** | A radio programmed from a computer to listen to almost any frequency (SDR), tools to open chips, time. | Read data, find flaws, prove they can. |
| **Someone close to the patient** | Frequent physical access to the Guardian (lives with or cares for the patient). | Watch, harm. |
| **Criminal group** | Money, teams, mass attacks over the internet. | Demand ransom (locking systems and charging to unlock them, so-called *ransomware*), sell data. |
| **Government** | A quantum computer (in the first years, only governments are likely to have one, see section 4.5), access to the manufacturing chain. | Spy on specific people, "harvest now, decrypt later". |

## 6.4 What the Guardian does, and when: the timeline

To know where it can be attacked, we first need to know **what it does at each moment**.

### Before anything: setup at the clinic (once)

1. The Guardian leaves the factory with **its own keys** stored in a security chip (*secure element*, the same kind of chip that keeps the keys of bank cards). These keys never leave the chip.
2. At the clinic, the Guardian is **registered with the hospital**: the hospital stores the Guardian's public signing key (ML-DSA), and the Guardian stores the hospital's public key. That way, each one can check that a message really came from the other.
3. **Pairing with the implant**, in a controlled room, with the **shield on** and the device very close to the patient. The new LTK never crossed the air unprotected.
4. The patient's old phone is **unpaired** from the implant, if the implant allows it (we do not know whether it does; see 6.8).
5. **AI learning period:** in the first 60 days, the AI learns what is normal for that patient (how many connections per day, heart-rate pattern, battery drain rate). After that, what it learned is frozen (see section 5.6).

### A normal exchange (for example, once a night)

| Step | What happens | How long (estimate) |
|---|---|---|
| 1. Check | The Guardian checks that its own battery is fine. The AI listens to the radio around it for strange devices transmitting. | A few seconds |
| 2. Shield on | The Guardian starts making noise around the implant. | Instant |
| 3. Connection | The Guardian connects to the implant using the stored LTK. The conversation is scrambled (encrypted with AES). | Less than 1 second |
| 4. Reading | It reads **only** data: battery, heart rate, arrhythmia episodes, current settings. It never sends a programming command. | A few seconds |
| 5. Shield off | It disconnects from the implant and stops the noise. | Instant |
| 6. AI analyzes | It compares the new data with the patient's pattern (battery dropping fast? setting changed with no appointment?). | Seconds |
| 7. Sending | It packs the data, seals the packet with ML-KEM (only the hospital opens it), signs it with ML-DSA (proves it came from this Guardian) and sends it through the phone or Wi-Fi to the hospital. The phone only carries the sealed packet and cannot read it. | Seconds |
| 8. Confirmation | The hospital replies with a signed "received". Only then does the Guardian delete its local copy. | Seconds |

### All the time, in the background

- **Radio AI watchman:** listens from time to time (to save battery) for any unknown device trying to talk to the implant. If it finds one, it **warns the patient and the hospital** and **turns the shield on by itself** for a short time (decision of December 22, 2026; see section 5.6). The AI runs on the Guardian itself (decision of December 23, 2026; see section 5.7). At the clinic, in "clinic mode", it only warns.

### From time to time

- **Guardian update:** a new version of the program arrives. The Guardian only installs it if the maker's digital signature (ML-DSA) is valid and the version is **newer** than the current one. It never installs during an exchange.
- **Guardian battery low:** it warns the patient days in advance.

### When something goes wrong

- **Guardian lost or stolen:** the patient reports it; the hospital **revokes the keys** of that Guardian; a new Guardian is paired at the clinic.
- **Guardian broken or out of battery:** the implant keeps working normally. Monitoring stops until the Guardian is back.

## 6.5 The attack surfaces

For each surface: **what the attack is**, **what damage it does** and **which defenses** we use. Damage uses three levels:

- 🔴 **High:** may affect the patient's health or expose many people's data.
- 🟠 **Medium:** leaks one patient's data or stops monitoring.
- 🟢 **Low:** a nuisance, but leaks nothing and does not affect health.

### 6.5.1 Theft or loss of the Guardian

**The attack:** someone takes the Guardian and tries to extract the keys from it, by opening the device, attaching wires to the test pins the chip uses at the factory (the "debug port") or measuring the chip's power consumption while it computes (a "side-channel" attack).

**The damage:** 🟠 to 🔴
- If they get the **LTK**: they read everything the implant sends from then on and decrypt old recordings of that implant, **without a quantum computer**. They can also connect to the implant as if they were the Guardian.
- If they get the **Guardian's keys with the hospital** (the Guardian's "identity"): they can send fake data to the hospital in the patient's name. *These keys live in the Guardian, so protecting them is the Guardian's job (secure element). The hospital's job is to revoke the identity of a stolen Guardian and distrust data that makes no sense. The keys of the hospital's own server are the hospital's responsibility and are out of scope (see 6.5.4).*
- They read any stored health data.

**The defenses:**
- **Keys in the secure element:** the keys with the hospital never leave the security chip, not even to the main processor. This kind of chip is built to resist people trying to open it.
- **An honest problem with the LTK:** the Bluetooth chip needs the LTK to scramble the conversation. So, during the connection, the LTK must be in the Bluetooth chip. The defense is: the LTK is stored encrypted in the secure element and only handed to the Bluetooth chip at exchange time, then erased. This **makes it harder**, but an attacker with a lab may still succeed.
- **Debug ports locked** at the factory.
- **Health data encrypted** inside the Guardian and deleted once the hospital confirms receipt.
- **Remote revocation:** the patient reports it and the hospital revokes the stolen Guardian's keys.
- **New pairing** of the implant with a new Guardian, at the clinic. *It depends on the implant being able to "forget" the old Guardian, which we do not know (6.8).*

**How to reduce the LTK risk even further** *(added on December 20, 2026)*

The key cannot be taken out of the Guardian, because it needs it to talk to the implant. But we can make sure that **stealing the device does not mean stealing the key**, and that a stolen key **is worth little and for a short time**:

1. **It only works on the patient's body.** The Guardian has a skin-contact sensor (like the Apple Watch, which locks when taken off the wrist). If it is taken off the body, it **locks the key** and only unlocks with a PIN or at the clinic. A more advanced version: the Guardian measures the heart rate through the skin and compares it with the rhythm the implant reports. If they do not match, it is not on the right patient.
2. **It erases everything if opened.** Sensors inside the case detect opening, light, sudden changes in temperature or voltage and **erase the keys at once**. It is the same trick as bank card machines.
3. **Change the key at every appointment.** The patient already goes to the clinic every 6 to 12 months. At each appointment, the Guardian is paired again (with the shield) and gets a new LTK. So a stolen key is worth **at most until the next appointment**.
4. **The past is already protected by the shield.** To use a stolen LTK against the past, the attacker would need to have **recorded** the old exchanges. Since every exchange happens with the shield on, old recordings are almost only noise. So a stolen LTK mainly threatens the **future**, until revocation and the new pairing.
5. **Keep little data.** The Guardian deletes health data once the hospital confirms receipt. Whoever steals the device finds almost nothing stored.
6. **A chip that hides the key even from its own program.** Some newer Bluetooth chips have a key area that feeds the key straight to the AES circuit, without the program being able to read it. *Whether this works for the Bluetooth LTK needs to be checked; it remains a research question.*

With this, the attack goes from "steal the device and read the key" to "steal the device **while it is on the patient's body**, open it without tripping the sensors and use the key before the next appointment or the revocation". It remains possible for a well-equipped lab, but it becomes much more expensive and much less rewarding.

### 6.5.2 Firmware (the Guardian's program)

**The attack:**
- Installing a fake program on the Guardian (over the air, through the USB cable or by opening the device).
- Installing an **old, official** version that had a known flaw (a *rollback* attack).
- Exploiting a bug in the program (for example, in the part of the program that runs Bluetooth, as happened with the SweynTooth flaws in 2020).

**The damage:** 🔴 A Guardian with a fake program can do everything its hardware can: read the implant, send fake data to the hospital, use the shield against the patient (6.5.5) and **try to send commands to the implant**.

**A very important point:** the rule "the Guardian only reads, never programs" is a rule **of the Guardian's program**. The implant does not know the Guardian promised to be read-only. If the program is replaced, that promise is gone. What limits the damage, in that case, is **what the implant itself allows** for this kind of pairing. Today, patient apps (such as Medtronic's phone app) seem to have read-only permission, and programming requires the clinic programmer. If so, even a hacked Guardian cannot reprogram the implant. *This is a hypothesis: manufacturers do not publish the permissions.*

**The defenses:**
- **Secure boot:** at power-on, the chip checks the program's signature before running it. A program without a valid signature does not run.
- **Updates signed with ML-DSA:** the signature is post-quantum, so not even a quantum computer can forge an update.
- **Anti-rollback counter:** the chip stores the number of the newest version ever installed and refuses older versions.
- **Splitting the functions into different parts:** the part that talks to the implant, the part that talks to the internet and the secure element are on separate processors. If the internet part is breached, it cannot directly touch the implant radio.
- **Reduced Bluetooth program:** the Guardian needs only a few Bluetooth functions. Less code, fewer flaws.

### 6.5.3 Bluetooth with the implant

**The attack:**
- **Recording the pairing** to break it with a quantum computer later ("harvest now, decrypt later"). This is the problem that started the whole project.
- **Pretending to be the implant** to the Guardian, sending fake data (for example, saying all is well when it is not).
- **Replaying old recorded messages** (*replay*).
- **Talking to the implant all the time** to drain its battery (a battery-exhaustion attack, shown by Halperin and colleagues in 2008).

**The damage:** 🟠 to 🔴

**The defenses:**
- **Shield on for every pairing and every exchange.**
- **Pairing only at the clinic**, in a controlled place and up close.
- **Using Bluetooth's "Secure Connections" mode**, which protects against impersonation (the old mode, called *Legacy*, can already be broken today, even without a quantum computer).
- **The connection encrypted with the LTK** already stops an impostor without the key from talking to the Guardian, and Bluetooth numbers its packets, which hinders anyone trying to replay old messages.
- **Frequency limit:** the Guardian has a limit on how many times per day it may connect to the implant. That way, not even a faulty Guardian becomes a "battery thief".
- **AI (the part that watches the implant):** if the implant's data does not match the patient's pattern, the Guardian warns the hospital.

### 6.5.4 The path to the hospital (phone, Wi-Fi, server)

**The attack:**
- Malware on the patient's phone, trying to read or alter the packet on the way.
- A fake server pretending to be the hospital.
- Taking down the internet or the phone so the data does not arrive.
- Breaking into the hospital's server.

**The damage:** 🟢 to 🔴. Along the path, the attacker can only **delay** the data. The hospital's server, if breached, exposes the data of **all patients** at once (🔴).

**The defenses:**
- **Packet sealed end to end with ML-KEM:** the packet is sealed on the Guardian and only opens at the hospital. The phone is just a "mail carrier" that cannot open the letter.
- **Digital signature (ML-DSA) in both directions:** the Guardian only accepts replies signed by the real hospital (the hospital's public key was stored at the clinic). The hospital only accepts packets signed by the registered Guardian.
- **Number and timestamp on each packet**, so nobody can resend an old packet as if it were new.
- **Local queue:** if the internet goes down, the Guardian stores the data (encrypted) and sends it later. If it goes too long without sending, it warns the patient.
- **The hospital's server is out of scope** of this study, but must be named as a risk: the Guardian protects the path, not the destination.

### 6.5.5 The shield used against the patient

**The attack:** a hacked (or faulty) Guardian turns on the shield when it should not, or does not turn it off.

**The damage:** 🟠
- **It blocks the implant's communication** with the clinic programmer and with any monitor. During an appointment or an emergency, the doctor may not be able to talk to the implant right away.
- **It disrupts other nearby devices** that use the same radio band: Wi-Fi, earbuds, and also **other medical devices** (insulin pumps and glucose sensors with Bluetooth), including other people's.
- **It drains the Guardian's own battery.**
- **It does not stop the pacemaker:** pacing the heart does not depend on radio. The implant keeps working.

**The defenses:**
- **Limit built into hardware, not software:** a simple circuit cuts the shield's transmitter after a few seconds, no matter what the program says. Not even a hacked program can keep the shield on.
- **Low power:** the shield only needs to cover a few meters around the patient.
- **"Clinic mode":** at the clinic and the hospital, the automatic shield is off and the AI only warns.
- **Physical button to turn off the Guardian**, which the patient or a doctor can use in an emergency.
- **Visible indicator** (a light) whenever the shield is on.

### 6.5.6 Fooling the AI

**The attack:**
- **Imitating normal:** the attacker makes their device look like the patient's phone or the clinic tablet, so the AI does not find it odd.
- **Poisoning the learning:** if the AI keeps learning over time, the attacker changes things very slowly, until the AI thinks the odd is normal.
- **Triggering false alarms on purpose:** making the AI fire all the time, so the shield turns on nonstop (draining battery) or the patient gets tired and ignores the alerts.
- **Hiding:** a spy who only records silently emits nothing. **No AI can notice.**

**The damage:** 🟢 to 🟠. The AI does not control the implant; it only **warns** and **turns on the shield**. So fooling the AI removes a layer of protection, but gives the attacker control of nothing.

**The defenses:**
- **The AI never decides anything dangerous on its own.** It can only warn and turn on the shield, and the shield has a time limit built into the circuit that no program can exceed.
- **Fixed rules alongside the AI:** some things always raise an alert, whatever the AI thinks (for example, an implant setting that changed with no appointment scheduled).
- **Frozen learning:** the patient's pattern is learned in the first 60 days and then does not change on its own. The only exception is after a clinic visit: the AI relearns only heart rate and pacing, which the doctor may have adjusted (section 5.6). That way, nobody can slowly "teach" the AI that an attack is normal.
- **Alarm limit:** if there are too many alarms, the Guardian warns the hospital ("something strange is happening") instead of turning the shield on nonstop.
- **Shield on every exchange, no exceptions:** against the silent spy, the defense is not the AI, it is the shield.

### 6.5.7 Supply chain (manufacturing and delivery)

**The attack:**
- A chip with a hidden function, coming from a supplier.
- A code library with a flaw or a back door.
- A counterfeit Guardian sold as genuine.
- **Theft of the maker's signing key:** with it, the attacker can sign fake updates for **every** Guardian.

**The damage:** 🔴. It is the hardest attack, but the one that reaches the most people at once.

**The defenses:**
- **Signing key kept in an electronic vault** (HSM, a device made only to keep keys), preferably requiring **more than one person** to sign an update.
- **A list of all the program's components** (SBOM, a kind of "ingredient list" for software). In the US this is already required by law for connected medical devices (section 524B of the Food, Drug and Cosmetic Act, in force since 2023).
- **Each Guardian has its own identity** in the secure element, registered with the hospital. A fake Guardian cannot register.
- **Staged updates:** first on a few devices, then on all.

### 6.5.8 The Guardian's battery running out

**The attack:** it is not exactly an attack; it may just happen. But an attacker can also **force** the battery to run out (false alarms that turn on the shield, fake connections that wake the radio).

**The damage:** 🟢 to 🟠. **The pacemaker keeps working.** What stops is monitoring and protection. During that time, the implant is as it was before the Guardian existed.

**The defenses:**
- **Warning days in advance** and a warning to the hospital if the Guardian goes silent.
- **Energy priority:** with low battery, the Guardian first cuts the AI's continuous watch and keeps only the shielded exchanges.
- **Alarm limit** (6.5.6) against anyone trying to drain the battery on purpose.
- **Fail-safe:** without battery, the Guardian simply stops. It never leaves the implant in a different state.

## 6.6 The real limits of the shield

The shield is the most innovative part of the proposal and, at the same time, the most fragile. We need to be honest about five limits.

### 1. The law restricts signal jammers

Radio jammers are banned for ordinary people in Brasil (Anatel) and in the US (FCC). This is a **cryptography and security** study, not a product project: so the legal question is not treated here as a technical limit, but in the final [Disclaimer](#disclaimer). What matters for security is the technical consequence: the shield must have **low power and short duration**, which is already among the defenses of section 6.5.5.

### 2. Bluetooth changes channel all the time

- Bluetooth Low Energy (BLE) hops among **40 channels** (like different radio stations) in the 2.4 GHz band. The original shield (Gollakota and colleagues, MIT, 2011) was designed for the MICS band, which is narrow, not for BLE.
- **The good news:** the Guardian is the one running the connection, so it **knows** which channel the implant will hop to at each moment. It can make noise only on that channel, at that moment, instead of blocking the whole band. That uses less energy and disturbs the neighbors less. Scenario G (chapter 7) confirmed it: the same protection with 37 times less total power. It also showed that hopping alone protects nothing, because the data needed to follow it travels in the clear at the start of each connection.
- **The bad news:** to hear the implant while making noise on the same channel, the Guardian needs to "subtract" its own noise from what it receives (like noise-cancelling headphones). That is hard to do in a small, battery-powered device. **It has never been tested with BLE.** According to the simulator's physical model (Scenario F, chapter 7), the Guardian would need to cancel 52 to 72 dB of its own noise, that is, make it 100 thousand to 10 million times weaker inside itself.

### 3. Battery

- Transmitting noise uses energy. Turning the shield on only during the exchange (a few seconds per night) helps a lot.
- But if the AI turns on the shield every time it notices something odd, the cost grows. That is why the shield has a time limit in hardware (6.5.5).
- **Exactly how much it uses, only a prototype will tell.**

### 4. Multi-antenna attacks (MIMO)

- Tippenhauer and colleagues (IEEE S&P, 2013) showed that an attacker with **two or more antennas** can separate the implant's signal from the shield's noise, using the direction each one comes from.
- The shield works best when the Guardian is **very close** to the implant (against the chest), because then the signal and the noise come from practically the same place, which makes this separation harder. But it does not prevent it.
- **The simulator confirmed (Scenario F, chapter 7):** against an ordinary receiver, the shield let nothing be recorded. Against a multi-antenna spy that cancels part of the noise, the spy broke 5% of pairings with the shield at normal power and 31% with a weak shield.
- **Conclusion:** the shield **makes recording costlier and harder**; it **is not a wall**.

### 5. The shield only protects what the Guardian sees

- The shield is only on during the exchanges the Guardian itself makes.
- If the implant talks to **another** device (the clinic programmer, an attacker's device), the shield is not there, unless the AI notices and turns it on.

### A detail that helps the shield

To break ECDH with a quantum computer, the spy needs to record **both public keys** of the pairing: the Guardian's and the implant's. If the shield covers only what the implant transmits, the implant's public key stays hidden, and the Guardian's alone is useless. In other words, **the shield does not need to be perfect in both directions**: it is enough to protect the implant's side well. *This was our own analysis, and the simulator confirmed it in Scenario D (chapter 7): the shield blocks only what the implant transmits, and it still protects the pairing.*

## 6.7 Summary: the threat map

| Surface | Main attack | Damage | Main defense | Any risk left? |
|---|---|---|---|---|
| Theft / loss | Extracting the LTK from the device | 🟠 to 🔴 | Secure element, locked ports, remote revocation, new pairing | Yes: a well-equipped lab can still get the LTK |
| Firmware | Fake program or old version | 🔴 | Secure boot, digital signature, refusing old versions, separate parts | Little, if the signing key is safe |
| BLE with the implant | Recording the pairing; draining the battery | 🟠 to 🔴 | Shield, pairing at the clinic, Secure Connections, connection limit | Yes: the ECDH math stays weak |
| Path to the hospital | Reading or altering the packet; fake server | 🟢 (path) / 🔴 (server) | Packet sealed with ML-KEM, digital signature both ways | Yes: a breach of the hospital server (out of scope) |
| Shield against the patient | Blocking the clinic and other devices | 🟠 | Time limit in hardware, low power, clinic mode, physical button | Little |
| Fooling the AI | Imitating normal, poisoning, false alarms | 🟢 to 🟠 | AI only warns; fixed rules; frozen learning | Yes: the silent spy is invisible |
| Supply chain | Stealing the signing key; fake chip | 🔴 | Key vault (HSM), signing by more than one person, component list, per-device identity | Yes: it is the hardest attack to prevent completely |
| Guardian battery | Running out (by itself or forced) | 🟢 to 🟠 | Warnings, energy priority, alarm limit | Does not affect the pacemaker |

### The Guardian's golden rules

1. **If the Guardian fails, the patient is left as they were before it existed.** The heart never depends on the Guardian.
2. **Read-only**, guaranteed in the program **and**, if possible, by the implant's own permissions.
3. **Nothing dangerous lives only in the program:** the shield limit and the connection limit are in hardware.
4. **Keys never leave the security chip** (with the honest exception of the LTK during the exchange).
5. **The AI warns, it does not command.**
6. **Everything the Guardian receives from outside must carry a digital signature** (ML-DSA).

## 6.8 Questions this chapter leaves open

Following the idea of section 4.6, these are well-founded questions that still have no public answer:

1. **Can the implant "forget" a paired device?** If the Guardian is stolen, can it be removed from the implant's list without going to the clinic? Without that, a stolen LTK is valid until the next pairing.
2. **What permissions does the implant give a "patient" type device?** If read-only, a hacked Guardian cannot reprogram the implant. If not, the risk changes a lot.
3. **How many devices does the implant accept as paired at the same time?** Does the patient's old phone keep access after the Guardian arrives?
4. **Does the shield work on BLE with a small device?** Can it hear the implant and make noise on the same channel at the same time, on a wearable's battery?
5. **Would a regulator (Anatel, FCC) accept a very low-power medical shield?** Is there any precedent?

## Sources for this chapter

- Halperin, D. et al. (2008). *Pacemakers and Implantable Cardiac Defibrillators: Software Radio Attacks and Zero-Power Defenses*. IEEE S&P. (battery-exhaustion attack)
- Gollakota, S. et al. (2011). *They Can Hear Your Heartbeats: Non-Invasive Security for Implantable Medical Devices*. ACM SIGCOMM. (the original shield)
- Tippenhauer, N. O.; Malisa, L.; Ranganathan, A.; Capkun, S. (2013). *On Limitations of Friendly Jamming for Confidentiality*. IEEE S&P. https://publications.cispa.saarland/2684
- Zhang, M.; Raghunathan, A.; Jha, N. K. (2013). *MedMon: Securing Medical Devices Through Wireless Monitoring and Anomaly Detection*. IEEE TBioCAS.
- Anatel. Resolution No. 760, February 6, 2023 (radiocommunication signal jammers). https://www.normasbrasil.com.br/norma/resolucao-760-2023_442215.html
- FDA. *Cybersecurity in Medical Devices: Quality System Considerations and Content of Premarket Submissions* (2025) and section 524B of the FD&C Act. https://www.fda.gov/medical-devices/digital-health-center-excellence/cybersecurity-medical-devices-frequently-asked-questions-faqs
- Medtronic. Security bulletin on SweynTooth (2020).

# 7. Simulator results

## 7.1 Short answer

The question from chapter 2 was: **can people who already have an implant be protected by an external device, or does the wireless hop between the implant and the Guardian make that impossible?**

The simulator's answer is: **yes, largely, but not completely.**

- **Guardian → hospital: protected.** No packet sealed with ML-KEM-768 was opened by the attacker, in any scenario.
- **Implant → Guardian: still ECDH.** The Guardian alone changes nothing on this hop. Only the radio shield can stop a recorder from capturing what Shor's algorithm needs, and the result depends heavily on where the spy is, what kind of receiver they have and how deep the implant is (section 7.5).
- **Active attacks are not prevented, only reported.** The Guardian is read-only and does not change the implant's rules. The AI and the rules detect most known attacks.
- **Nothing detects a silent recorder.**

## 7.2 How the tests were done

The simulator was written in Python and lives in the LatticeHeart repository. It has four parts:

1. **Protocol and cryptography:** the three phases of BLE Secure Connections pairing (ECDH P-256), with the real order, size and state (clear or encrypted) of each message. On the hospital side, ML-KEM-768 (FIPS 203).
2. **Devices as objects:** implant, Guardian (read-only, keeps the implant's key), phone (only carries sealed packets) and hospital.
3. **Simulated quantum attacker:** since no quantum computer able to run Shor exists yet, an "oracle" plays that role: it returns the private key for any ECDH public key the attacker has recorded. The oracle **never** works against ML-KEM. The attacker only uses what its antenna recorded.
4. **Synthetic patient:** battery, average, minimum and maximum heart rate, pacing percentage, lead impedance and arrhythmia episodes. The values are invented and come from no real patient or manufacturer.

All results below can be reproduced with the repository's scripts (section 7.9). The code has 145 automated tests, which run about 99% of its lines.

## 7.3 Scenario A: how it is today

The reader (phone app) pairs directly with the implant and reads one night of telemetry.

| Measure | Result |
|---|---|
| Bytes on the air (pairing + one night) | 324 |
| Bytes in the clear | 246 (76%) |
| ECDH public keys in the clear | 2, 64 bytes each |
| Did the future attacker rebuild the key? | Yes |
| What they read | Exactly what the implant sent |

One night's reading takes only 18 bytes (12 of header and 6 per arrhythmia episode). It is little, but it reveals the patient's battery, heart rhythm and arrhythmias.

## 7.4 Scenarios B and C: the Guardian without a shield, and years under the same key

**Scenario B.** With the Guardian in the middle, the hop to the hospital now uses ML-KEM. Each 12-byte reading becomes a 1,128-byte sealed packet (1,088 for ML-KEM, 12 for the *nonce*, a number used only once, and 16 for the seal that shows whether anyone tampered with the packet). The attacker recorded every packet from the phone and opened **0**. But the implant → Guardian hop stays the same as in Scenario A: without a shield, the attacker reads **every** night.

**Scenario C.** The implant pairs once and uses the same Long Term Key (LTK) for years.

| After | Nights exposed | Pairings the attacker must break |
|---|---|---|
| 1 year | 365 | 1 |
| 5 years | 1,825 | 1 |
| 10 years | 3,650 | 1 |

Breaking **one** pairing opens **every** night recorded under it. That is why pairing is the most important moment to protect.

## 7.5 Scenarios D, E, F and G: the radio shield

**Scenario D.** The Guardian turns on the shield in every exchange it starts, including the pairing done at the clinic. For each shield strength, 1,000 patients were simulated, each with a pairing and 10 nights. "Effectiveness" is the chance that an implant packet reaches the spy too damaged to be recorded. It is an **assumption** that sums up distance, antennas and power.

| Shield effectiveness | Pairings broken | Nights read |
|---|---|---|
| 0% (no shield) | 100% | 100% |
| 50% | 24.4% | 5.9% |
| 75% | 6.4% | 0.4% |
| 90% | 1.0% | 0.0% |
| 99% | 0.0% | 0.0% |

Why it works: to rebuild the key, the attacker needs the **implant's** public key. If it is not recorded, not even Shor helps. This confirms the idea from chapter 6 that the shield only needs to hide the implant's side.

**Scenario E.** Scenario D draws each packet separately, like one coin per packet. That is optimistic, because a real spy's luck does not change packet by packet. Scenario E keeps the same average packet loss and changes only **how the loss is grouped**:

- **independent:** each packet is a separate coin (the Scenario D model);
- **per exchange:** luck is drawn once per night, and the spy gets the whole exchange or nothing;
- **fixed position:** luck is drawn once and for all. It is the neighbor with a good antenna, who always succeeds or never does.

| Shield | Spy | Pairings broken | Nights read |
|---|---|---|---|
| 50% | independent | 27.6% | 6.7% |
| 50% | per exchange | 47.0% | 24.0% |
| 50% | fixed position | 50.5% | 50.5% |
| 90% | independent | 1.2% | 0.0% |
| 90% | per exchange | 9.0% | 0.8% |
| 90% | fixed position | 9.2% | 9.2% |
| 99% | independent | 0.0% | 0.0% |
| 99% | per exchange | 0.2% | 0.0% |
| 99% | fixed position | 0.7% | 0.7% |

**This is the study's most important result about the shield.** Against a well-placed spy, a 90% shield does not protect everyone a little. It protects 9 out of 10 patients completely and leaves the tenth **fully exposed, every night**. For this spy, the share of pairings broken is simply 100% minus the shield's effectiveness. In other words, effectiveness becomes the share of patients protected, and the shield must get close to 100% to be worth it against a targeted attack. The real situation lies somewhere among the three rows, and nobody knows where yet.

**Scenario F: the shield with radio physics.** Scenarios D and E use a guessed "effectiveness". Scenario F replaces that number with a simple physical model. The implant's packet and the Guardian's noise travel to the spy and weaken with distance, with the body (the signal leaves from inside the chest) and with fading (slow variations from one night to the next and fast ones on every packet). The spy only records a packet if the implant's signal is at least 10 dB above the noise arriving with it. The **dB** (decibel) compares strengths: every 10 dB more means 10 times stronger, so 10 dB is 10 times, 20 dB is 100 times and 30 dB is 1,000 times. The shield's power appears in **dBm**: 0 dBm is 1 milliwatt, the power of ordinary Bluetooth, 10 dBm is 10 times that and −10 dBm is 10 times less. The spy is always in the best place for them, on the side opposite the Guardian, with a 10 dB directional antenna. We tested two spies: an ordinary receiver and a **MIMO** receiver, with several antennas, able to cancel 25 dB of the noise (Tippenhauer and colleagues, 2013). There were 300 patients per case, each with a pairing and 10 nights. **All numbers in the model are textbook assumptions, not measurements.**

Without a shield, the spy hears the implant at 10 m (96% of packets) and, at 30 m, about half the packets. With the shield on:

| Shield power | Spy | Distance | Pairings broken | Nights read |
|---|---|---|---|---|
| −10 dBm | ordinary | 1 to 30 m | 0 to 0.3% | 0% |
| 0 dBm | ordinary | 1 to 30 m | 0% | 0% |
| −10 dBm | MIMO | 1 m | 46.0% | 19.3% |
| −10 dBm | MIMO | 3 m | 30.7% | 11.1% |
| −10 dBm | MIMO | 30 m | 14.0% | 2.5% |
| 0 dBm | MIMO | 3 m | 5.3% | 0.3% |
| 10 dBm | MIMO | 3 m | 0.3% | 0% |

What weighs most is body loss, the most uncertain number in the model (spy at 3 m, shield at 0 dBm):

| Body loss | MIMO spy: pairings broken | Nights read | Cancellation the Guardian needs |
|---|---|---|---|
| 10 dB (shallow implant) | 59.0% | 34.6% | 47 dB |
| 25 dB (default) | 5.0% | 0.3% | 62 dB |
| 35 dB (deep implant) | 0% | 0% | 72 dB |

What Scenario F teaches:

- **Distance barely matters.** The implant and the Guardian are close to each other and far from the spy, so both signals weaken together. Being farther away does not help the spy separate one from the other.
- **What decides is the margin** between the shield's noise and the implant's signal. An ordinary receiver drowns at every power tested. A MIMO spy recovers a good part of that margin.
- **More power closes the gap, but at a price.** The Guardian has to keep hearing the implant while making noise. For that, it must cancel 52 to 72 dB of its own noise, and that has never been shown on a small BLE device.
- **The result depends on the patient.** With an implant close to the skin, the MIMO spy breaks more than half the pairings. With a deep implant, the shield works well, but the Guardian needs even more cancellation.

In short: the physical model does not say the shield works or fails. It shows **what it depends on**: the shield's power, the spy's kind of receiver, the implant's depth and whether the Guardian can listen while jamming. These are exactly the things a bench test would need to measure. That test was left out of the scope of this study (section 9.4).

### Scenario G: can the spy follow the channel hops?

Bluetooth Low Energy does not stay on one frequency. It has 37 data **channels** (like neighboring radio stations, each 2 MHz wide) and **hops** to another channel every few milliseconds. Both sides compute the next channel with a public rule, the "channel selection algorithm". The simulator now uses both official versions of this rule, checked against the examples that come in the Bluetooth specification itself.

The weak spot is that **the rule's data travels in the clear**. At the start of every connection, a packet called CONNECT_IND states, with no protection, everything needed to compute the hops. Whoever hears this packet follows the whole conversation.

For the "harvest now, decrypt later" attack, the recorder needs specific packets: at the clinic pairing, both public keys and both random numbers; on each night, the two packets at the start that turn the LTK into that night's key, plus at least one data packet. We tested four spies, all only listening:

| Spy | What it does |
|---|---|
| 1 cheap radio | listens on one of the 3 channels where the connection starts and catches the start 1 time in 3. If it misses, it stays on one channel, sees the conversation pass a few times, works out the hops and starts following |
| 3 cheap radios | one on each start channel: always catches the start and follows everything |
| parked radio | stays on a single channel and never follows |
| wideband radio | records the whole band at once; hopping does not matter |

Results (1,000 patients per row, one pairing and 10 nights each, all 37 channels in use):

| Shield | Spy | Pairings broken | Nights recorded | Nights readable later |
|---|---|---|---|---|
| off | 1 cheap radio | 34.8% | 33.0% | 11.2% |
| off | 3 cheap radios | 100% | 100% | 100% |
| off | parked radio | 0% | 0.5% | 0% |
| off | wideband radio | 100% | 100% | 100% |
| on | 1 cheap radio | 0.5% | 4.5% | 0% |
| on | 3 cheap radios | 0.9% | 13.2% | 0.1% |
| on | parked radio | 0% | 0% | 0% |
| on | wideband radio | 1.5% | 12.9% | 0.2% |

*With the shield on, the spy is the toughest one from Scenario F: a MIMO receiver that cancels 25 dB of the noise, shield at 0 dBm, spy at 3 m. With only 10 channels in use (when Wi-Fi occupies part of the band), the numbers barely change.*

What Scenario G teaches:

- **Channel hopping does not protect.** Three cheap radios, or one wideband radio, record everything when the shield is off. Even a single cheap radio catches about a third.
- **What matters is the start of the connection.** Each night's keys and numbers come in the first packets. A lone radio that missed the start needs about 3 seconds to work out the hops, and by then the important packets have passed.
- **Hopping helps the Guardian aim.** Since the Guardian starts the connection, it chose the hops and knows the next channel. So the shield only needs to make noise on 2 MHz at a time, not on the whole band. That gives the same protection with 37 times less total power (15.7 dB less), which uses less battery and disturbs Wi-Fi and the neighbors less.
- **With the shield, the MIMO spy broke 1% to 1.5% of pairings,** against about 5% in Scenario F. The difference is that here the public key takes 3 small packets, and the spy needs all of them. If Bluetooth uses long packets, the key fits in a single packet, and the number goes back to near Scenario F.

## 7.6 The active attacks

Six attacks were simulated against the same patient. Since we do not know the real implant's permission rules, they became two parameters: **open pairing** (any device can pair, the worst case) and **closed pairing** (only the clinic pairs).

| Attack | What the attacker does | Does it work? (open / closed) |
|---|---|---|
| Silent recorder | Only records the air | always (it only listens) |
| Fake pairing | Pairs with the implant using "Just Works" | 100% / 0% |
| Battery drain | Opens thousands of connections (2,238 in the example, 1.1% of battery in one day) | 100% / 100% |
| Malicious command | Fake pairing, then changes the minimum rate (50 → 100 bpm in the example) | 100% / 0% |
| Replay | Resends an old clinic command | 0% / 0% (the integrity check refuses it) |
| Stealthy drain | Few connections per day (12 to 19), below the rules' limit of 20 | 100% / 100% |

The central point: **whether an attack works depends only on the implant, never on the Guardian.** The Guardian is read-only and cannot close the implant's pairing.

## 7.7 Detection: rules against AI

The dataset has 50 synthetic patients and 365 days each (18,250 days), with labeled attacks. Three detectors were compared on the same 7,625 test days (patients 26 to 50, days 61 to 365):

- **Rules (MedMon style):** six fixed rules, such as "pairing from an unknown device" and "20 or more connections in a day". No learning.
- **Per-patient AI:** learns each person's normal in the first 60 days and compares each day with it, measuring how many times the usual variation each number is from the typical value. It is explained in detail in section 5.6. It relearns heart rate and pacing during the 14 days after a clinic visit.
- **Global AI (Isolation Forest, a kind of AI that separates what is unusual from what is common):** a single model, trained on the normal days of another 25 patients.

Share of attack days with an alarm:

| Attack | Rules | Per-patient AI | Global AI |
|---|---|---|---|
| Silent recorder | 0% | 0% | 0% |
| Fake pairing | 80.3% | 80.3% | 42.4% |
| Battery drain | 95.2% | 91.9% | 75.8% |
| Malicious command | 100% | 100% | 88.2% |
| Replay | 93.8% | 93.8% | 0% |
| Stealthy drain | **0%** | **72.6%** | 54.8% |
| False alarms per patient per year | 0 | 0 | 7.6 |
| Model size | 24 bytes | 96 bytes | 227,680 bytes |

What this shows:

1. **On known attacks, simple rules and AI tie.** The rules are even slightly better on battery drain.
2. **The per-patient AI wins when the attack is designed to escape the rules.** The stealthy drain stays below the fixed limit of 20 connections. The rules caught 0%, and the per-patient AI caught 72.6%.
3. **The per-patient AI fits on a small chip:** 96 bytes. The global AI is 2,000 times larger, misses more and raises false alarms.
4. **Far from the Guardian, almost nothing is seen.** When the attack happens out of the Guardian's radio range, only the night's telemetry is left. The malicious command still shows up (100%, because the rhythm changes), but fake pairing and replay become invisible.
5. **The zero false alarms are an effect of the synthetic data.** With real heart rates, the AI gave about 2 false alarms per patient per year (see "With real heart rates", just below).
6. **Where the AI runs matters for response time.** On the Guardian, alarm and shield arrive on the same night for 100% of the attacks caught. On the phone, 86%; in the cloud, 81%, because they depend on the phone being near and online (section 5.7).

### With real heart rates

The simulator's patients are invented, and that could make the AI look better than it is. So we tested the AI with **heart rates from real people**. We found no public data from pacemaker patients, day by day, over months. So we used free public data from Fitbit watches worn by ordinary volunteers:

- **PMData** (Thambawita and colleagues, 2020): 16 people in Norway, about 5 months (November 2019 to March 2020), one heart-rate reading every 5 seconds.
- **Fitabase Fitbit data** (Furberg and colleagues, 2016): 15 people, up to 6 weeks.

We grouped each person's heart rate into per-minute averages and then into a daily summary: average, minimum and maximum. Days with less than 10 hours of watch on the wrist were ignored. Each simulated patient received the days of one real person, in order. Everything else stayed simulated: radio, battery, attacks and clinic visits. We also applied the pacemaker rule that does not let the heart drop below the programmed minimum rate. That way, a malicious command that raises this rate still shows up in the heart rate.

**First test, heart rates only.** The AI learned each person's normal in the first 60 days and looked at the following days, with no attack at all. So any alarm here is false:

| Limit (how many times the usual variation) | False alarms per person per year |
|---|---|
| 4 times | 7.5 |
| 5 times | 4.3 |
| 6 times (what the AI uses) | 1.6 |

Thirteen of the 16 people had no alarm at all at the limit of 6. The other three had whole days with the heart much faster than their normal, for example on January 1st. We do not know the reason for each (a party, illness, stress), because the data does not say.

**Second test, complete.** We used the same 80 simulated people with invented heart rates and then with real heart rates, from the 10 PMData volunteers who had at least 137 days of data:

| | Rules, invented | AI, invented | Rules, real | AI, real |
|---|---|---|---|---|
| False alarms per patient per year | 0 | 0 | 0 | 1.9 |
| Fake pairing | 86.2% | 86.2% | 86.2% | 86.2% |
| Battery drain | 96.2% | 88.5% | 96.2% | 88.5% |
| Malicious command | 100% | 100% | 100% | 100% |
| Replay | 97.1% | 97.1% | 97.1% | 97.1% |
| Stealthy drain | 0% | 69.0% | 0% | 69.0% |

What this shows:

1. **With real heart rates, false alarms appear that the invented ones did not give:** about 2 per patient per year. Ordinary day-to-day variation is similar in both cases (3 to 4 beats per minute). What the invented data lacked were the rare, unusual days.
2. **The AI keeps catching the attacks just as well.** The attacks show up in the radio and in the pacemaker's programmed rhythm, not in the natural heart rate.
3. **The fixed rules are not affected,** because they do not look at heart rate.
4. **Two false alarms per year seem acceptable,** since each one only warns and turns on the shield for a short time. But it is a real cost, and anyone using the Guardian needs to know it. Lowering the limit to catch more attacks would increase false alarms.

*Limits: the volunteers do not have pacemakers, a wrist watch measures with more error than an implant, and 16 people is few.*

## 7.8 The final table

Each column adds one layer of protection to the previous column. Shield assumed at 90%.

| Threat | Today | Guardian with crypto only | + shield | + AI |
|---|---|---|---|---|
| Silent quantum recorder (radio) | 100% of nights read | 100% of nights read | 0% of nights read (1.2% of pairings broken); spy in a fixed position: 10.2% | same (not seen) |
| Phone uploads recorded | exposed (assumption: apps use ordinary internet cryptography, which the quantum computer would break) | 0% opened | 0% opened | 0% opened |
| Fake pairing | not seen | not seen | not seen | seen in 80.3% |
| Battery drain | not seen | not seen | not seen | seen in 91.9% |
| Malicious command | not seen | not seen | not seen | seen in 100% |
| Replay | not seen | not seen | not seen | seen in 93.8% |
| Stealthy drain | not seen | not seen | not seen | seen in 72.6% (rules: 0%) |

**And the two hypotheses from chapter 4?** The simulator's result is the same under both, because the radio protocol is the same: the handshake is still ECDH, whether it lives in firmware (hypothesis A) or in hardware (hypothesis B). What changes is the Guardian's role. Under hypothesis A, it protects until a firmware update is proven safe. Under hypothesis B, it is the only possible protection until the implant is replaced.

## 7.9 How to reproduce the results

```bash
pip install -r requirements.txt
python scripts/run_scenarios.py          # scenarios A to G (sections 7.3 to 7.5)
python scripts/trace_guardian_night.py   # one Guardian night, step by step
python scripts/trace_radio_night.py      # physical shield, packet by packet (Scenario F)
python scripts/trace_hopping.py          # one connection: channel hops and the four spies (Scenario G)
python scripts/trace_attacks.py          # the six attacks (section 7.6)
python scripts/run_detection.py          # rules against AI (section 7.7)
python scripts/compare_ai_placement.py   # where the AI runs: Guardian, phone or cloud (section 5.7)
python scripts/test_real_heart.py --daily examples/real_heart_daily_pmdata.csv --baseline 60 --min-test-days 75   # the AI with real heart rates (section 7.7)
python scripts/final_table.py            # the final table (section 7.8)
```

The key bytes change on every run, because they are random. Scenario C also uses a random patient, so the number of arrhythmia episodes changes. The percentages of scenarios D, E, F and G and of detection use fixed seeds and repeat.

More detail on the code (package layout, per-scenario explanations and step-by-step example outputs) is in the [technical documentation](docs/TECHNICAL.md).

## Sources for this chapter

- LatticeHeart repository (this study's simulator).
- NIST FIPS 203 (2024). *Module-Lattice-Based Key-Encapsulation Mechanism Standard* (ML-KEM).
- Bluetooth SIG. *Bluetooth Core Specification*, Vol. 3, Part H (Security Manager Protocol).
- Zhang, M.; Raghunathan, A.; Jha, N. K. (2013). *MedMon: Securing Medical Devices Through Wireless Monitoring and Anomaly Detection*. IEEE Transactions on Biomedical Circuits and Systems.
- Liu, F. T.; Ting, K. M.; Zhou, Z.-H. (2008). *Isolation Forest*. IEEE ICDM.
- Gollakota, S. et al. (2011). *They Can Hear Your Heartbeats: Non-Invasive Security for Implantable Medical Devices*. ACM SIGCOMM.
- Tippenhauer, N. O. et al. (2013). *On Limitations of Friendly Jamming for Confidentiality*. IEEE S&P.

# 8. Limitations

Every study has limits. These are this one's, explained directly.

## 8.1 The conversation between the implant and the Guardian still uses the old method

The Guardian does not change the implant. Between the two, the conversation still uses ECDH, the method a quantum computer would break. The radio shield lowers the chance of someone recording this conversation, but it does not change the math. If the pairing is recorded a single time, every following night is exposed (Scenario C).

## 8.2 The shield is the weakest part of the model

- **In scenarios D and E, the shield's strength is a guess.** A single number ("effectiveness") sums up distance, antennas and power. We do not know what a real shield can achieve.
- **The spy's position changes everything.** With the same 90% shield, the result ranges from 1.2% to 9.2% of pairings broken, depending on the spy (Scenario E). Against a well-placed spy, the shield must get close to 100%.
- **Scenario F's radio model is also simple.** It accounts for distance, body loss and natural signal variations, but all the numbers come from textbooks, not measurements. We did not simulate a real body or real antennas. Body loss, the most uncertain number, moves the result from 0% to 59% of pairings broken.
- **A multi-antenna spy** can cancel part of the shield's noise (Tippenhauer and colleagues, 2013). In Scenario F, such a spy went from 0% to up to 46% of pairings broken when the shield was weak.
- **Listening while making noise** has never been done on a small Bluetooth device. According to Scenario F, the Guardian would need to cancel 52 to 72 dB of its own noise, that is, make it 100 thousand to 10 million times weaker inside itself.
- **Channel hopping hides nothing.** The hop data travels in the clear at the start of each connection. Three cheap radios record everything when the shield is off (Scenario G). Scenario G also simplifies: one packet per side on each hop, short packets and a spy in range for the whole connection.
- **The shield only covers conversations the Guardian starts.** If another device talks to the implant, the shield only turns on if the AI notices.

## 8.3 Active attacks are not prevented

The Guardian only reads, it never sends commands. If the implant accepts pairing from any device, a fake device can pair and send commands, with or without the Guardian. The AI only warns and turns on the shield.

## 8.4 The data is invented

The patient, the attacks and "normal daily life" were invented by us in the simulator. That is why the attacks are easy to separate from normal days, and the result of zero false alarms does not hold in the real world. An AI that does well here has only shown that it learned **our** model, not real patients.

We have partly tested this already: with real heart rates from 16 volunteers wearing Fitbit watches (section 7.7), the AI gave about 2 false alarms per person per year, instead of zero. But these volunteers do not have pacemakers, and the radio, the battery and the attacks remain invented.

## 8.5 Simplifications in Bluetooth

Some of Bluetooth's internal calculations (those that create the keys from the agreed secret) were replaced by a similar, simpler calculation (HKDF). The order of messages, the sizes and what travels in the clear follow the official specification. The format of the implant's data is ours, not a manufacturer's. Using ML-KEM between the Guardian and the hospital is our proposal, not part of the Bluetooth standard.

## 8.6 Lack of manufacturer data

We do not know where the cryptography runs inside the implant (chapter 4), whether it accepts pairing from any device, how many devices it keeps paired, or whether a paired device can send commands. In the simulator, each of these unknowns became an option that can be switched on or off.

## 8.7 Other limitations

- **It only applies to Bluetooth implants.** Implants that use the MICS radio band have other risks.
- **Nobody knows when the quantum computer will arrive.** Estimates vary widely.
- **The Guardian itself can be attacked,** and it keeps the implant's key. See [chapter 6](#6-threat-model-of-the-guardian-what-if-someone-attacks-the-guardian-itself).
- **Blocking radio signals is banned in Brasil, with exceptions only for public bodies.** See the [Disclaimer](#disclaimer).

# 9. Conclusion: what we did and what was left out

## 9.1 The final scope: a cryptography study

This work is **a study**, focused on the **cryptography** (encryption) of Bluetooth pacemakers in the face of the quantum computer. It is not a product project.

On December 25, 2026, we decided to close the work here. Building the real Guardian, testing the shield with real radios and taking the idea to manufacturers and regulators are other projects, much larger ones, that would need a team, a lab, authorizations and money. They are recorded below as **out of scope**, so that it is clear what this study shows and what it does not.

## 9.2 What we did

1. **We found the weak link.** In Bluetooth pairing, the implant and the reader agree on the key with ECDH P-256, which a quantum computer would break. AES-128, which scrambles the data afterwards, stays safe (chapter 2).
2. **We showed why the problem already exists today.** Through the "harvest now, decrypt later" attack, someone can record the conversation now and decrypt it in the future. Since the implant uses the same key (LTK) for years, a single recording of the pairing opens years of data (chapters 2 and 7, Scenario C).
3. **We gathered what is known and what is not** about manufacturers: which implants use Bluetooth and where the cryptography likely runs inside the chip. Since manufacturers do not publish this, we worked with two well-founded hypotheses (chapter 4).
4. **We explained the 5-to-8-year risk window:** implants placed before the quantum computer arrives still work for a few years after it, until the generator is replaced (chapter 4).
5. **We proposed the Guardian Device:** an external, temporary, read-only device that talks to the implant the old way and sends the data to the hospital with post-quantum cryptography (ML-KEM). It also has a radio shield and a simple AI, which runs on the Guardian itself (chapter 5).
6. **We mapped how the Guardian itself could be attacked** and which design rules reduce the damage (chapter 6).
7. **We built the LatticeHeart simulator,** in Python, with real cryptography and 145 automated tests. The code is in this repository (chapter 3).
8. **We tested the proposal in the simulator,** in seven scenarios (A to G), with attacks that only listen and attacks that act, and compared simple rules with the AI. We also tested the AI with heart rates from real people (chapter 7).
9. **We answered the research question** (section 9.3).

## 9.3 The answer

The question was: **can people who already have an implant be protected by an external device, or does the wireless hop between the implant and the Guardian make that impossible?**

The answer, in the simulator, is **yes, largely, but not completely**:

- **The path to the hospital is protected.** With ML-KEM, the quantum computer opens nothing on this hop.
- **The hop between the implant and the Guardian still uses the old method (ECDH).** Cryptography alone does not solve this hop. Only the radio shield can make recording harder, and how much it helps depends on assumptions we did not measure.
- **Active attacks are noticed, but not prevented.** The Guardian only reads and does not change the implant's rules.
- **A silent recorder is detected by nothing.**

The result holds under both hypotheses of chapter 4. The final solution is still to replace the implant with a model that has post-quantum cryptography from the factory. The Guardian is a bridge until then.

## 9.4 What was left out, and why

| What was left out | Why | What it means for the results |
|---|---|---|
| **Building the real Guardian** (physical device) | Outside the focus, which is cryptography. It would need hardware engineering, clinical trials and approval from Anvisa (Brasil's health regulator). | The Guardian exists only as a proposal and in the simulator. |
| **Testing the shield with real radios** (bench test) | Outside the focus. Also, Anatel's rule bans owning and using signal jammers, with no exception for research (see the Disclaimer). A test plan was written on December 24, 2026, but nothing was bought, powered or sent. | The shield's strength remains an **assumption**. It is the weakest point of the study. |
| **Consulting Anatel** | The bench test will not be done, so the consultation is not needed. The question was drafted in the plan, not sent. | The reading of the law is ours, not legal advice. |
| **Asking manufacturers** | They are very unlikely to answer (section 4.6). | Where the cryptography runs remains a hypothesis. |
| **Testing with data from pacemaker patients** | We found no public data from these patients. | The AI was tested with invented patients and with volunteers wearing Fitbit watches, not with real patients. |
| **Measuring body loss and a real antenna model** | It would need a specialized lab. | The radio numbers come from textbooks, and body loss changes the result a lot (chapter 8). |
| **Visual interface and API for the simulator** | Left for whenever a colleague wants to build the front-end. | It does not affect the results. The simulator runs from the command line. |
| **Validating the simulator with a cardiologist** | Beyond the reach of this study. | The format of the implant's data is ours, not a manufacturer's. |

## 9.5 If someone wants to continue

These are the paths that would change the result most, in order of importance. They are not part of this study.

1. **Measure a real shield,** in an authorized lab and within the law, to replace the model's main assumption with a measurement.
2. **Test the AI with real pacemaker data,** in partnership with a hospital or manufacturer.
3. **Answer the questions only manufacturers can answer:**
   - Does the implant accept pairing from any device, or only at the clinic?
   - Can a paired device program the implant?
   - Can the implant forget an old pairing?
   - Can the handshake (ECDH) be updated by firmware (hypothesis A)?
4. **Study the legal and medical side:** what Anatel and Anvisa would require of a device like the Guardian.

# 10. References

*References follow the ABNT standard from Brasil, used in the original Portuguese text.*

AGÊNCIA NACIONAL DE TELECOMUNICAÇÕES (Brasil). **Resolution No. 760, of February 6, 2023**. On radiocommunication signal jammers. Brasília: Anatel, 2023. Available at: https://www.normasbrasil.com.br/norma/resolucao-760-2023_442215.html. Accessed: 22 Dec. 2026.

BABBUSH, R.; NEVEN, H. **Safeguarding cryptocurrency by disclosing quantum vulnerabilities responsibly**. Google Research Blog, 2026. Available at: https://research.google/blog/safeguarding-cryptocurrency-by-disclosing-quantum-vulnerabilities-responsibly/. Accessed: 22 Dec. 2026.

BLUETOOTH SPECIAL INTEREST GROUP. **Bluetooth Core Specification**. Vol. 3, Part H: Security Manager Specification. Kirkland: Bluetooth SIG. Available at: https://www.bluetooth.com/specifications/specs/. Accessed: 22 Dec. 2026.

BLUETOOTH SPECIAL INTEREST GROUP. **Bluetooth Core Specification**. Vol. 6, Part B: Link Layer Specification (section 4.5.8, channel selection algorithms #1 and #2) and Part C: Sample Data. Kirkland: Bluetooth SIG. Available at: https://www.bluetooth.com/specifications/specs/. Accessed: 24 Dec. 2026.

BOUR, G.; MOE, M. E. G.; BORGAONKAR, R. Experimental security analysis of connected pacemakers. *In*: INTERNATIONAL JOINT CONFERENCE ON BIOMEDICAL ENGINEERING SYSTEMS AND TECHNOLOGIES (BIOSTEC), 15., 2022. **Proceedings** [...]. Volume 1: BIODEVICES. Setúbal: SciTePress, 2022. p. 35-45. DOI: 10.5220/0010816900003123.

CAIN, M.; XU, Q.; KING, R.; PICARD, L. R. B.; LEVINE, H.; ENDRES, M.; PRESKILL, J.; HUANG, H.-Y.; BLUVSTEIN, D. Shor's algorithm is possible with as few as 10,000 reconfigurable atomic qubits. **arXiv**, 2603.28627, 30 Mar. 2026. Available at: https://arxiv.org/abs/2603.28627. Accessed: 22 Dec. 2026.

CYBERSECURITY AND INFRASTRUCTURE SECURITY AGENCY (United States). **ICSMA-17-241-01**: Abbott Laboratories' Accent/Anthem, Accent MRI, Assurity/Allure, and Assurity MRI pacemaker vulnerabilities. Washington, DC: CISA, 2017. Available at: https://www.cisa.gov/news-events/ics-medical-advisories/icsma-17-241-01. Accessed: 22 Dec. 2026.

CYBERSECURITY AND INFRASTRUCTURE SECURITY AGENCY (United States). **ICSMA-19-080-01**: Medtronic Conexus radio frequency telemetry protocol. Washington, DC: CISA, 2019. Available at: https://www.cisa.gov/news-events/ics-medical-advisories/icsma-19-080-01. Accessed: 22 Dec. 2026.

DENNING, T.; FU, K.; KOHNO, T. Absence makes the heart grow fonder: new directions for implantable medical device security. *In*: USENIX WORKSHOP ON HOT TOPICS IN SECURITY (HotSec), 3., 2008, San Jose. **Proceedings** [...]. Berkeley: USENIX, 2008. Available at: https://www.usenix.org/conference/hotsec-08/absence-makes-heart-grow-fonder-new-directions-implantable-medical-device. Accessed: 22 Dec. 2026.

FOOD AND DRUG ADMINISTRATION (United States). **Cybersecurity in medical devices**: quality system considerations and content of premarket submissions. Silver Spring: FDA, 2025. Available at: https://www.fda.gov/medical-devices/digital-health-center-excellence/cybersecurity-medical-devices-frequently-asked-questions-faqs. Accessed: 22 Dec. 2026.

FURBERG, R.; BRINTON, J.; KEATING, M.; ORTIZ, A. **Crowd-sourced Fitbit datasets 03.12.2016-05.12.2016**. [S. l.]: Zenodo, 2016. Dataset. DOI: 10.5281/zenodo.53894.

GOLLAKOTA, S.; HASSANIEH, H.; RANSFORD, B.; KATABI, D.; FU, K. They can hear your heartbeats: non-invasive security for implantable medical devices. *In*: ACM SIGCOMM CONFERENCE, 2011, Toronto. **Proceedings** [...]. New York: ACM, 2011. p. 2-13.

HALPERIN, D.; HEYDT-BENJAMIN, T. S.; RANSFORD, B.; CLARK, S. S.; DEFEND, B.; MORGAN, W.; FU, K.; KOHNO, T.; MAISEL, W. H. Pacemakers and implantable cardiac defibrillators: software radio attacks and zero-power defenses. *In*: IEEE SYMPOSIUM ON SECURITY AND PRIVACY, 2008, Oakland. **Proceedings** [...]. Los Alamitos: IEEE, 2008. p. 129-142. DOI: 10.1109/SP.2008.31.

KATZ, D.; AKIYAMA, T. Pacemaker longevity: the world's longest-lasting VVI pacemaker. **Annals of Noninvasive Electrocardiology**, v. 12, n. 3, p. 223-226, 2007. DOI: 10.1111/j.1542-474X.2007.00165.x. Available at: https://pmc.ncbi.nlm.nih.gov/articles/PMC6931941. Accessed: 22 Dec. 2026.

LATTICEHEART. **Simulator of pacemaker BLE pairing against a future quantum attacker**. Code repository, 2026.

LIU, F. T.; TING, K. M.; ZHOU, Z.-H. Isolation forest. *In*: IEEE INTERNATIONAL CONFERENCE ON DATA MINING (ICDM), 8., 2008, Pisa. **Proceedings** [...]. Los Alamitos: IEEE, 2008. p. 413-422. DOI: 10.1109/ICDM.2008.17.

MEDTRONIC. **SweynTooth vulnerabilities**. Security bulletin. Minneapolis: Medtronic, 4 Mar. 2020. Available at: https://www.medtronic.com/en-us/e/product-security/security-bulletins/medtronic-security-alert-sweyntooth.html. Accessed: 22 Dec. 2026.

MEDTRONIC, INC. **Establishing a secure communication link**. Assignee: Medtronic, Inc. US 12.088.634. Filed: 5 Dec. 2022. Granted: 10 Sep. 2024. Available at: https://patents.justia.com/patent/12088634. Accessed: 22 Dec. 2026.

MIT NEWS. **New chip can protect wireless biomedical devices from quantum attacks**. Cambridge: Massachusetts Institute of Technology, 23 Apr. 2026. Available at: https://news.mit.edu/2026/new-chip-can-protect-wireless-biomedical-devices-from-quantum-attacks-0423. Accessed: 22 Dec. 2026.

MOSCA, M.; PIANI, M. **Quantum threat timeline report**. 7. ed. Toronto: Global Risk Institute; evolutionQ, 2026.

NATIONAL INSTITUTE OF STANDARDS AND TECHNOLOGY (United States). **FIPS 203**: module-lattice-based key-encapsulation mechanism standard. Gaithersburg: NIST, 2024. DOI: 10.6028/NIST.FIPS.203.

NATIONAL INSTITUTE OF STANDARDS AND TECHNOLOGY (United States). **FIPS 204**: module-lattice-based digital signature standard. Gaithersburg: NIST, 2024. DOI: 10.6028/NIST.FIPS.204.

NATIONAL INSTITUTE OF STANDARDS AND TECHNOLOGY (United States). **NIST IR 8547**: transition to post-quantum cryptography standards. Final version. Gaithersburg: NIST, 2026.

NATIONAL SECURITY AGENCY (United States). **Commercial National Security Algorithm Suite 2.0 (CNSA 2.0)**. Fort Meade: NSA, 2022.

NORDIC SEMICONDUCTOR. **nRF52805 System-on-Chip**: product page. Trondheim: Nordic Semiconductor, [n.d.]. Available at: https://www.nordicsemi.com/Products/nRF52805. Accessed: 23 Dec. 2026.

NORDIC SEMICONDUCTOR. **nRF52840 System on Chip**: product page. Trondheim: Nordic Semiconductor, [n.d.]. Available at: https://www.nordicsemi.com/Products/nRF52840. Accessed: 23 Dec. 2026.

QUTECH. **What do new quantum resource estimates mean for encryption?** Delft: QuTech, 9 Apr. 2026. Available at: https://qutech.nl/2026/04/09/expert-commentary-what-do-new-quantum-resource-estimates-mean-for-encryption/. Accessed: 22 Dec. 2026.

SORBER, J.; SHIN, M.; PETERSON, R.; CORNELIUS, C.; MARE, S.; PRASAD, A.; MAROIS, Z.; SMITHAYER, E.; KOTZ, D. An amulet for trustworthy wearable mHealth. *In*: WORKSHOP ON MOBILE COMPUTING SYSTEMS AND APPLICATIONS (HotMobile), 13., 2012, San Diego. **Proceedings** [...]. New York: ACM, 2012. DOI: 10.1145/2162081.2162092. Available at: https://cs.dartmouth.edu/dfk/research/sorber-amulet/index.html. Accessed: 22 Dec. 2026.

THE QUANTUM INSIDER. **U.S. restricts exports of critical quantum computing technologies**. 14 Dec. 2026. Available at: https://thequantuminsider.com/2026/12/14/u-s-restricts-exports-of-critical-quantum-computing-technologies/. Accessed: 22 Dec. 2026.

THAMBAWITA, V. *et al.* PMData: a sports logging dataset. *In*: ACM MULTIMEDIA SYSTEMS CONFERENCE (MMSys), 11., 2020, Istanbul. **Proceedings** [...]. New York: ACM, 2020. p. 231-236. DOI: 10.1145/3339825.3394926. Data at: https://datasets.simula.no/pmdata/. Accessed: 24 Dec. 2026.

TIPPENHAUER, N. O.; MALISA, L.; RANGANATHAN, A.; CAPKUN, S. On limitations of friendly jamming for confidentiality. *In*: IEEE SYMPOSIUM ON SECURITY AND PRIVACY, 2013, Berkeley. **Proceedings** [...]. Los Alamitos: IEEE, 2013. p. 160-173. DOI: 10.1109/SP.2013.21. Available at: https://publications.cispa.saarland/2684. Accessed: 22 Dec. 2026.

XU, F.; QIN, Z.; TAN, C. C.; WANG, B.; LI, Q. IMDGuard: securing implantable medical devices with the external wearable guardian. *In*: IEEE INFOCOM, 2011, Shanghai. **Proceedings** [...]. Los Alamitos: IEEE, 2011. p. 1862-1870. DOI: 10.1109/INFCOM.2011.5934987.

ZHANG, M.; RAGHUNATHAN, A.; JHA, N. K. MedMon: securing medical devices through wireless monitoring and anomaly detection. **IEEE Transactions on Biomedical Circuits and Systems**, v. 7, n. 6, p. 871-881, Dec. 2013. DOI: 10.1109/TBCAS.2013.2245664.

**Notes on the references**

- Denning et al. (HotSec 2008): the papers from this workshop were published online only, without page numbers, so the reference has no pages.
- Sorber et al. (HotMobile 2012): the paper number in the ACM proceedings could not be checked, because the ACM and Dartmouth sites did not open.
- The 2024 survey on Bluetooth pairing in pacemakers, cited in the initial proposal, was left out because we could not find the full reference.

# Disclaimer

This is an **academic study of cryptography and security**. The Guardian Device is a **research proposal**, tested in a simulator. It **is not a product**, it was not built and it must not be used on patients. Building the device was left out of the scope of this study (chapter 9).

## About the radio shield (jamming)

- Devices that block radio signals are **restricted by law**. In Brasil, [Anatel Resolution No. 760 of 2023](https://informacoes.anatel.gov.br/legislacao/resolucoes/2023/1842-resolucao-760) bans selling, owning and using signal jammers. The exceptions are for public bodies, in cases such as prisons, public security and defense. Private individuals and companies cannot be authorized, and we found no exception for research. In the US, the FCC bans their sale and use by the public.
- In our reading, a shield like the Guardian's **could not be authorized under the current rule**. For a patient to use one, the rule itself would have to change, in Brasil and probably in other countries. No request or consultation was made to Anatel.
- **What we could not check:** Anatel Resolution No. 792, of October 2026, changed several rules, and we could not read its text. On December 24, 2026, Anatel's page still showed the ban. This is our reading, not legal advice.

## About the Guardian as a medical device

- A device that connects to a pacemaker would be a **medical device** and would need approval from **Anvisa** in Brasil (and from the FDA in the US), plus clinical trials and the involvement of the implant's manufacturer.

## About ethics

- The study is **defensive**: the goal is to protect patients. No test was done on real implants or on people. The attacks described appear only as far as needed to explain the defenses.
