"""
hospital.py
===========
The hospital: holds the only ML-KEM decapsulation key that opens the
Guardian's sealed packets.
"""
from latticeheart.core import crypto
from latticeheart.core.telemetry import DailyTelemetry


class Hospital:
    """Holds the only key that opens the Guardian's packets."""

    def __init__(self):
        """Creates the hospital's ML-KEM key pair; the private part never leaves it."""
        self.encapsulation_key, self._decapsulation_key = crypto.ml_kem_768_keygen()
        self.inbox: list[DailyTelemetry] = []

    def receive(self, packet: bytes) -> DailyTelemetry:
        """Opens one sealed packet and stores the reading."""
        reading = DailyTelemetry.from_bytes(crypto.open_sealed(self._decapsulation_key, packet))
        self.inbox.append(reading)
        return reading
