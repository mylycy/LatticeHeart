"""
devices.py
==========
The characters of the simulation as real objects, each with its own keys
and its own rules:

  Implant   - the pacemaker. Unchanged: BLE with ECDH, accepts "Just Works"
              pairing, sends telemetry encrypted with the bonded LTK.
  Guardian  - our proposal. Keeps the implant's LTK, reads telemetry every
              night with the radio shield on, seals it with ML-KEM for the
              hospital. Read-only: it has no way to send commands.
  Phone     - only a carrier. It moves sealed packets and cannot open them.
  Hospital  - holds the ML-KEM decapsulation key and opens the packets.
  Air       - the radio channel between implant and Guardian, plus the
              spy's antenna that records everything it can hear.
  Shield    - the Guardian's radio shield (jamming), simulated.

Everything happens inside one Python program: nothing here touches a real
radio or a real device.
"""
import random
from dataclasses import dataclass, field

from latticeheart import crypto
from latticeheart.protocol import (
    PDU,
    QuantumOracle,
    Transcript,
    decrypt_session,
    encrypted_session,
    pair_with_ecdh,
)
from latticeheart.telemetry import DailyTelemetry, TelemetryGenerator


class Shield:
    """
    Simulated radio shield owned by the Guardian.

    While it is on, each packet sent by the protected device (the implant)
    has a chance (`effectiveness`) of reaching the spy's antenna too damaged
    to record. The Guardian itself still receives the packet.

    ASSUMPTIONS (not proven, to be discussed in the study):
      - the Guardian knows the BLE hop sequence of its own connection, so it
        only needs to jam the current channel, only while the implant talks;
      - the Guardian can cancel its own jamming signal (full-duplex), so it
        still hears the implant. This has never been shown on a BLE wearable;
      - `effectiveness` stands for everything we cannot model here:
        distance, antennas (MIMO attackers can separate signals), power.
    The shield also only exists during exchanges the Guardian starts.
    """

    def __init__(self, protects: str, effectiveness: float, rng: random.Random):
        if not 0.0 <= effectiveness <= 1.0:
            raise ValueError("effectiveness must be between 0 and 1")
        self.protects = protects
        self.effectiveness = effectiveness
        self.rng = rng
        self.active = False
        self.activations = 0

    def on(self) -> None:
        self.active = True
        self.activations += 1

    def off(self) -> None:
        self.active = False

    def blocks(self, pdu: PDU) -> bool:
        return self.active and pdu.sender == self.protects and self.rng.random() < self.effectiveness


class Air:
    """
    The radio channel. Has the same `capture()` method as a Transcript, so the
    functions in protocol.py can "send" through it without any change.

      - `delivered`: every packet, as the legitimate devices received it
      - `recorded`:  only what the spy's antenna managed to record
      - `jammed`:    packets the shield kept away from the spy
    """

    def __init__(self):
        self.delivered = Transcript()
        self.recorded = Transcript()
        self.jammed: list[PDU] = []
        self.shield: Shield | None = None

    def capture(self, pdu: PDU) -> None:
        self.delivered.capture(pdu)
        if self.shield is not None and self.shield.blocks(pdu):
            self.jammed.append(pdu)
        else:
            self.recorded.capture(pdu)


class Implant:
    """The pacemaker, exactly as it is today. We do not change anything here."""

    def __init__(self, name: str = "Implant", seed: int | None = None):
        self.name = name
        self.telemetry = TelemetryGenerator(seed)
        self.bonds: dict[str, bytes] = {}  # who it is paired with -> LTK

    def accept_pairing(self, air: Air, central: str, oracle: QuantumOracle | None = None) -> bytes:
        """Accepts pairing from anyone in range ("Just Works": no screen, no PIN)."""
        ltk = pair_with_ecdh(air, central, self.name, oracle)
        self.bonds[central] = ltk
        return ltk

    def serve_reading(self, air: Air, central: str, session: int, day: int) -> DailyTelemetry:
        """Sends the day's telemetry to a bonded device, encrypted with that bond's LTK."""
        if central not in self.bonds:
            raise PermissionError(f"{central} is not bonded with {self.name}")
        reading = self.telemetry.day(day)
        encrypted_session(air, session, central, self.name, self.bonds[central], reading.to_bytes())
        return reading


class Guardian:
    """
    The Guardian Device: a read-only post-quantum bridge.

    It keeps the implant's LTK (not the phone), turns the shield on before
    every exchange it starts, and seals each reading with ML-KEM so only
    the hospital can open it.
    """

    READ_ONLY = True

    def __init__(self, hospital_encapsulation_key: bytes, shield: Shield | None = None, name: str = "Guardian"):
        self.name = name
        self.hospital_key = hospital_encapsulation_key
        self.shield = shield
        self.implant_ltk: bytes | None = None
        self.session_counter = 0
        self.log: list[str] = []

    def _shield_on(self, air: Air) -> None:
        if self.shield is not None:
            air.shield = self.shield
            self.shield.on()
            self.log.append("shield ON")

    def _shield_off(self, air: Air) -> None:
        if self.shield is not None:
            self.shield.off()
            self.log.append("shield OFF")

    def pair_with_implant(self, air: Air, implant: Implant, oracle: QuantumOracle | None = None) -> None:
        """Pairing in the clinic, with the shield on the whole time."""
        self._shield_on(air)
        try:
            self.implant_ltk = implant.accept_pairing(air, self.name, oracle)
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
        self.log.append(f"night {session}: read {len(plaintext)} bytes of telemetry")
        if not seal:
            return None
        packet = crypto.seal(self.hospital_key, plaintext)
        self.log.append(f"night {session}: sealed with ML-KEM-768 -> {len(packet)} bytes")
        return packet

    def send_command(self, *args, **kwargs):
        """The Guardian never programs the implant. This is a design rule."""
        raise PermissionError("Guardian is read-only: it never sends commands to the implant")


@dataclass
class Phone:
    """Only carries sealed packets to the hospital. Holds no key that opens them."""
    carried: list[bytes] = field(default_factory=list)
    uploaded: list[bytes] = field(default_factory=list)  # what an internet spy could record

    def carry(self, packet: bytes) -> None:
        self.carried.append(packet)

    def upload_to(self, hospital: "Hospital") -> list[DailyTelemetry]:
        readings = []
        while self.carried:
            packet = self.carried.pop(0)
            self.uploaded.append(packet)
            readings.append(hospital.receive(packet))
        return readings


class Hospital:
    """Holds the only key that opens the Guardian's packets."""

    def __init__(self):
        self.encapsulation_key, self._decapsulation_key = crypto.ml_kem_768_keygen()
        self.inbox: list[DailyTelemetry] = []

    def receive(self, packet: bytes) -> DailyTelemetry:
        reading = DailyTelemetry.from_bytes(crypto.open_sealed(self._decapsulation_key, packet))
        self.inbox.append(reading)
        return reading
