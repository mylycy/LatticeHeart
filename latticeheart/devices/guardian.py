"""
guardian.py
===========
The Guardian Device: our proposal. A read-only post-quantum bridge that keeps
the implant's LTK, turns the shield on for every exchange it starts and seals
each reading with ML-KEM so only the hospital can open it.
"""
from latticeheart.core import crypto
from latticeheart.core.protocol import QuantumOracle, decrypt_session
from latticeheart.core.telemetry import DailyTelemetry
from latticeheart.devices.air import Air, Shield
from latticeheart.devices.implant import Implant


class Guardian:
    """
    The Guardian Device: a read-only post-quantum bridge.

    It keeps the implant's LTK (not the phone), turns the shield on before
    every exchange it starts, and seals each reading with ML-KEM so only
    the hospital can open it.
    """

    READ_ONLY = True

    def __init__(self, hospital_encapsulation_key: bytes, shield: Shield | None = None, name: str = "Guardian"):
        """Creates the Guardian with the hospital's public ML-KEM key and an optional shield."""
        self.name = name
        self.hospital_key = hospital_encapsulation_key
        self.shield = shield
        self.implant_ltk: bytes | None = None
        self.session_counter = 0
        self.last_reading: DailyTelemetry | None = None
        self.log: list[str] = []

    def _shield_on(self, air: Air) -> None:
        """Puts the shield on the air and turns it on (if the Guardian has one)."""
        if self.shield is not None:
            air.shield = self.shield
            self.shield.on()
            self.log.append("shield ON")

    def _shield_off(self, air: Air) -> None:
        """Turns the shield off (if the Guardian has one)."""
        if self.shield is not None:
            self.shield.off()
            self.log.append("shield OFF")

    def pair_with_implant(self, air: Air, implant: Implant, oracle: QuantumOracle | None = None) -> None:
        """Pairing in the clinic, with the shield on the whole time."""
        self._shield_on(air)
        try:
            self.implant_ltk = implant.accept_pairing(air, self.name, oracle, clinic_mode=True)
            self.log.append("paired with implant")
        finally:
            self._shield_off(air)

    def nightly_exchange(self, air: Air, implant: Implant, day: int, seal: bool = True) -> bytes | None:
        """
        One night: shield on -> read the implant -> shield off -> seal for the hospital.
        Returns the sealed packet for the phone to carry (or None if seal=False).
        """
        if self.implant_ltk is None:
            raise RuntimeError("Guardian is not paired with the implant")
        self.session_counter += 1
        session = self.session_counter
        self._shield_on(air)
        try:
            implant.serve_reading(air, self.name, session, day)
        finally:
            self._shield_off(air)
        # The Guardian decrypts what its own radio received (it holds the LTK).
        plaintext = decrypt_session(air.delivered, session, self.implant_ltk, self.name, implant.name)
        self.last_reading = DailyTelemetry.from_bytes(plaintext)
        self.log.append(f"night {session}: read {len(plaintext)} bytes of telemetry")
        if not seal:
            return None
        packet = crypto.seal(self.hospital_key, plaintext)
        self.log.append(f"night {session}: sealed with ML-KEM-768 -> {len(packet)} bytes")
        return packet

    def send_command(self, *args, **kwargs):
        """The Guardian never programs the implant. This is a design rule."""
        raise PermissionError("Guardian is read-only: it never sends commands to the implant")
