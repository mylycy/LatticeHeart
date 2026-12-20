"""
attacker.py
===========
The future quantum attacker ("harvest now, decrypt later").

Today it records:
  - the radio around the patient (whatever the antenna manages to capture)
  - the phone's uploads to the hospital (for example on public Wi-Fi)

Years later, with a quantum computer (simulated by QuantumOracle), it tries
to read everything it stored. It never gets anything except the recordings.
"""
from dataclasses import dataclass, field

from latticeheart.protocol import QuantumOracle, Transcript, attacker_recover_ltk, decrypt_session
from latticeheart.telemetry import DailyTelemetry


@dataclass
class AttackReport:
    ltk_recovered: bool = False
    nights_recorded: int = 0
    nights_read: int = 0
    readings: list[DailyTelemetry] = field(default_factory=list)
    sealed_packets_recorded: int = 0
    sealed_packets_opened: int = 0


class QuantumAttacker:
    def __init__(self, oracle: QuantumOracle):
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
        Tries the phone uploads. They are sealed with ML-KEM-768: Shor's
        algorithm does not apply, so the oracle has no key to give.
        """
        report = report or AttackReport()
        report.sealed_packets_recorded = len(packets)
        report.sealed_packets_opened = 0
        for packet in packets:
            kem_ciphertext = packet[:1088]
            if self.oracle.recover_private_key(kem_ciphertext) is not None:  # never true for ML-KEM
                report.sealed_packets_opened += 1
        return report
