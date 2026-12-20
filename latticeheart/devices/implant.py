"""
implant.py
==========
The pacemaker, exactly as it is today: BLE with ECDH, "Just Works" pairing,
telemetry encrypted with the bonded LTK. We never change its cryptography.
"""
from latticeheart.core import crypto
from latticeheart.core.protocol import (
    OPCODE_SET_LOWER_RATE,
    PDU,
    QuantumOracle,
    connect_request,
    encrypted_session,
    pair_with_ecdh,
    session_key_for,
)
from latticeheart.core.telemetry import DailyTelemetry, TelemetryGenerator
from latticeheart.devices.air import Air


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
