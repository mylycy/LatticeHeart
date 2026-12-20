"""
quantum_attacker.py
===================
The future quantum attacker ("harvest now, decrypt later").

Today it records:
  - the radio around the patient (whatever the antenna manages to capture)
  - the phone's uploads to the hospital (for example on public Wi-Fi)

Years later, with a quantum computer (simulated by QuantumOracle), it tries
to read everything it stored. It never gets anything except the recordings.
"""
from dataclasses import dataclass, field

from latticeheart.core import crypto
from latticeheart.core.protocol import QuantumOracle, Transcript, attacker_recover_ltk, decrypt_session
from latticeheart.core.telemetry import DailyTelemetry


@dataclass
class AttackReport:
    """What the attacker managed to get: the key, the nights it read and the sealed packets it opened."""
    ltk_recovered: bool = False
    nights_recorded: int = 0
    nights_read: int = 0
    readings: list[DailyTelemetry] = field(default_factory=list)
    sealed_packets_recorded: int = 0
    sealed_packets_opened: int = 0


class QuantumAttacker:
    """The future attacker: it only has its recordings and a (simulated) quantum computer."""

    def __init__(self, oracle: QuantumOracle):
        """Keeps the oracle that stands in for Shor's algorithm."""
        self.oracle = oracle

    def attack_radio(self, recorded: Transcript, central: str, peripheral: str) -> AttackReport:
        """Breaks the pairing (if enough was recorded) and decrypts every night it can."""
        report = AttackReport(nights_recorded=len(recorded.sessions))
        ltk = attacker_recover_ltk(recorded, self.oracle, central, peripheral)
        if ltk is None:
            return report
        report.ltk_recovered = True
        for session in recorded.sessions:
            try:
                plaintext = decrypt_session(recorded, session, ltk, central, peripheral)
            except LookupError:
                continue  # a packet of this night was jammed: nothing to decrypt
            report.readings.append(DailyTelemetry.from_bytes(plaintext))
        report.nights_read = len(report.readings)
        return report

    def attack_sealed_packets(self, packets: list[bytes], report: AttackReport | None = None) -> AttackReport:
        """
        Tries to open the recorded phone uploads.

        They are sealed with ML-KEM-768. The oracle only knows ECDH keys
        (Shor's algorithm does not break ML-KEM), so the attacker has no
        decapsulation key. It still tries, with a key pair of its own, and
        counts how many packets actually open. The result "0 opened" rests on
        the assumption that ML-KEM is safe from quantum computers.
        """
        report = report or AttackReport()
        report.sealed_packets_recorded = len(packets)
        report.sealed_packets_opened = 0
        _, guessed_key = crypto.ml_kem_768_keygen()
        for packet in packets:
            try:
                crypto.open_sealed(guessed_key, packet)
                report.sealed_packets_opened += 1
            except Exception:
                pass  # wrong key: AES-GCM integrity check fails
        return report
