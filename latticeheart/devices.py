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
    OPCODE_SET_LOWER_RATE,
    PDU,
    QuantumOracle,
    Transcript,
    connect_request,
    decrypt_session,
    encrypted_session,
    pair_with_ecdh,
    session_key_for,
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
        """Creates a shield that protects one device's packets with the given effectiveness (0 to 1)."""
        if not 0.0 <= effectiveness <= 1.0:
            raise ValueError("effectiveness must be between 0 and 1")
        self.protects = protects
        self.effectiveness = effectiveness
        self.rng = rng
        self.active = False
        self.activations = 0

    def on(self) -> None:
        """Turns the shield on and counts the activation."""
        self.active = True
        self.activations += 1

    def off(self) -> None:
        """Turns the shield off."""
        self.active = False

    def blocks(self, pdu: PDU) -> bool:
        """Decides, packet by packet, whether the spy loses this packet."""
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
        """Starts an empty channel with no shield."""
        self.delivered = Transcript()
        self.recorded = Transcript()
        self.jammed: list[PDU] = []
        self.shield: Shield | None = None

    def find(self, name: str, sender: str | None = None, session: int = 0) -> PDU:
        """Looks up a packet as the legitimate devices received it."""
        return self.delivered.find(name, sender, session)

    def capture(self, pdu: PDU) -> None:
        """Sends one packet: devices always get it, the spy only if the shield did not jam it."""
        self.delivered.capture(pdu)
        if self.shield is not None and self.shield.blocks(pdu):
            self.jammed.append(pdu)
        else:
            self.recorded.capture(pdu)


class Implant:
    """
    The pacemaker, exactly as it is today. We do not change its cryptography.

    ASSUMPTIONS we cannot confirm (manufacturers do not publish them, see
    chapter 6.8 of the study), exposed as parameters so we can test both ways:
      - `pairing_open`: accepts "Just Works" pairing from anyone in range.
        If False, it only pairs in clinic mode (for example with a magnet or
        a programmer session at the clinic);
      - `bonded_devices_can_program`: any bonded device may change settings.
        If False, only devices bonded in clinic mode (the clinic programmer)
        may change settings.
    """

    BATTERY_COST_PER_CONNECTION = 0.0005  # % of battery per extra connection (simulated)

    def __init__(self, name: str = "Implant", seed: int | None = None,
                 pairing_open: bool = True, bonded_devices_can_program: bool = True):
        """Creates the implant with its own simulated patient and the assumptions to test."""
        self.name = name
        self.telemetry = TelemetryGenerator(seed)
        self.bonds: dict[str, bytes] = {}  # who it is paired with -> LTK
        self.programmers: set[str] = set()  # devices bonded in clinic mode
        self.pairing_open = pairing_open
        self.bonded_devices_can_program = bonded_devices_can_program
        self.lower_rate_bpm = 50
        self.extra_drain_percent = 0.0

    def accept_pairing(self, air: Air, central: str, oracle: QuantumOracle | None = None,
                       clinic_mode: bool = False) -> bytes:
        """Accepts pairing ("Just Works": no screen, no PIN) if pairing is open or in clinic mode."""
        if not (self.pairing_open or clinic_mode):
            air.capture(PDU("Phase 1", "Pairing Request", central, b"\x01\x03\x00\x09\x10\x07\x07", True))
            air.capture(PDU("Phase 1", "Pairing Failed", self.name, b"\x05\x05", True))  # 0x05 = pairing not supported
            raise PermissionError(f"{self.name} is not accepting new pairings")
        ltk = pair_with_ecdh(air, central, self.name, oracle)
        self.bonds[central] = ltk
        if clinic_mode:
            self.programmers.add(central)
        return ltk

    def accept_connection(self, air: Air, central: str, session: int) -> None:
        """Answers a connection request. Every connection costs a little battery."""
        connect_request(air, session, central, self.name)
        self.extra_drain_percent += self.BATTERY_COST_PER_CONNECTION

    def receive_command(self, air: Air, central: str, session: int, command_pdu: PDU) -> bool:
        """
        Tries to decrypt and apply a command. Returns True if it was applied.
        A wrong key (for example a replayed old packet) fails the integrity
        check: the implant drops the connection and nothing changes.
        """
        allowed = self.bonded_devices_can_program or central in self.programmers
        if central not in self.bonds or not allowed:
            air.capture(PDU("Session", "LL_REJECT", self.name, b"\x06", True, session))
            return False
        key = session_key_for(air, session, self.bonds[central], central, self.name)
        nonce = command_pdu.payload[:crypto.AES_CCM_NONCE_BYTES]
        try:
            command = crypto.decrypt_aes_ccm(key, nonce, command_pdu.payload[crypto.AES_CCM_NONCE_BYTES:])
        except Exception:
            air.capture(PDU("Session", "LL_TERMINATE_MIC_FAILURE", self.name, b"\x3d", True, session))
            return False
        if command[0] == OPCODE_SET_LOWER_RATE:
            self.lower_rate_bpm = command[1]
        return True

    def serve_reading(self, air: Air, central: str, session: int, day: int) -> DailyTelemetry:
        """Sends the day's telemetry to a bonded device, encrypted with that bond's LTK."""
        if central not in self.bonds:
            raise PermissionError(f"{central} is not bonded with {self.name}")
        reading = self.telemetry.day(day, self.extra_drain_percent, self.lower_rate_bpm)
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


@dataclass
class Phone:
    """Only carries sealed packets to the hospital. Holds no key that opens them."""
    carried: list[bytes] = field(default_factory=list)
    uploaded: list[bytes] = field(default_factory=list)  # what an internet spy could record

    def carry(self, packet: bytes) -> None:
        """Keeps a sealed packet until the next upload."""
        self.carried.append(packet)

    def upload_to(self, hospital: "Hospital") -> list[DailyTelemetry]:
        """Hands every carried packet to the hospital and returns what the hospital read."""
        readings = []
        while self.carried:
            packet = self.carried.pop(0)
            self.uploaded.append(packet)
            readings.append(hospital.receive(packet))
        return readings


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
