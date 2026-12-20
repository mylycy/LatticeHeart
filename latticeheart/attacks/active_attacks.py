"""
active_attacks.py
=================
Simulated attacks for Phase 4, plus the legitimate clinic visit they must be
told apart from. Everything runs inside the simulation: no real radio, no
real device, and attacks are modeled only at the level of "which packets
are sent and what the implant does with them".

Each function receives a Day (the world for one day) and returns a short
description of what happened.

  passive_recording   a silent recorder: sends nothing, so it leaves no trace
  fake_pairing        an unknown device pairs with the implant ("Just Works")
  battery_drain       an unknown device opens thousands of connections
  malicious_command   fake pairing, then an unscheduled settings change
  replay              an old clinic command is re-sent with a spoofed address
  stealthy_drain      a drain that stays just under a known alarm threshold
                      (fewer than 20 connections a day), to test detectors
                      against an attacker who knows the rules
"""
import random
from dataclasses import dataclass, field

from latticeheart.devices import Air, Implant
from latticeheart.core.protocol import (
    OPCODE_SET_LOWER_RATE,
    PDU,
    QuantumOracle,
    send_command,
    start_encryption,
)

CLINIC = "Clinic"


@dataclass
class Day:
    """Everything an attack or a clinic visit needs to act on one day."""
    implant: Implant
    air: Air
    rng: random.Random
    oracle: QuantumOracle = field(default_factory=QuantumOracle)
    session: int = 1000                         # session numbers for non-Guardian connections
    recorded_clinic_command: PDU | None = None  # what a spy captured at an earlier clinic visit

    def next_session(self) -> int:
        """Returns a new, unused session number for the next connection."""
        self.session += 1
        return self.session


def clinic_setup(day: Day) -> dict:
    """Implant day: the clinic programmer pairs and sets the first lower rate."""
    day.implant.accept_pairing(day.air, CLINIC, day.oracle, clinic_mode=True)
    return clinic_visit(day, force_change=True)


def clinic_visit(day: Day, force_change: bool = False) -> dict:
    """Routine follow-up. Sometimes the doctor legitimately changes the lower rate."""
    session = day.next_session()
    day.implant.accept_connection(day.air, CLINIC, session)
    changed = force_change or day.rng.random() < 0.3
    if not changed:
        return {"event": "clinic_visit", "setting_changed": False}
    new_rate = day.rng.choice([45, 50, 55, 60, 65, 70])
    pdu = send_command(day.air, session, CLINIC, day.implant.name, day.implant.bonds[CLINIC],
                       bytes([OPCODE_SET_LOWER_RATE, new_rate]))
    day.implant.receive_command(day.air, CLINIC, session, pdu)
    day.recorded_clinic_command = pdu
    return {"event": "clinic_visit", "setting_changed": True, "lower_rate_bpm": new_rate}


def passive_recording(day: Day) -> dict:
    """A silent recorder: it sends nothing, so nothing on the air changes."""
    return {"event": "passive_recording", "packets_sent": 0}


def fake_pairing(day: Day) -> dict:
    """An unknown device connects and tries to pair with the implant."""
    stranger = f"Unknown-{day.rng.randrange(1 << 16):04x}"
    session = day.next_session()
    day.implant.accept_connection(day.air, stranger, session)
    try:
        day.implant.accept_pairing(day.air, stranger)
    except PermissionError:
        return {"event": "fake_pairing", "device": stranger, "bonded": False}
    return {"event": "fake_pairing", "device": stranger, "bonded": True}


def battery_drain(day: Day) -> dict:
    """An unknown device opens 1,500 to 2,500 connections, each one costing battery."""
    stranger = f"Unknown-{day.rng.randrange(1 << 16):04x}"
    attempts = day.rng.randint(1500, 2500)
    before = day.implant.extra_drain_percent
    for _ in range(attempts):
        day.implant.accept_connection(day.air, stranger, day.next_session())
    return {"event": "battery_drain", "device": stranger, "connections": attempts,
            "battery_lost_percent": round(day.implant.extra_drain_percent - before, 3)}


def stealthy_drain(day: Day) -> dict:
    """An unknown device opens 12 to 19 connections, just under the rules' limit of 20."""
    stranger = f"Unknown-{day.rng.randrange(1 << 16):04x}"
    attempts = day.rng.randint(12, 19)
    for _ in range(attempts):
        day.implant.accept_connection(day.air, stranger, day.next_session())
    return {"event": "stealthy_drain", "device": stranger, "connections": attempts}


def malicious_command(day: Day) -> dict:
    """Fake pairing, then a command that raises the lower rate to 85-100 bpm."""
    paired = fake_pairing(day)
    stranger = paired["device"]
    if not paired["bonded"]:
        return {"event": "malicious_command", "device": stranger, "applied": False}
    session = day.next_session()
    day.implant.accept_connection(day.air, stranger, session)
    new_rate = day.rng.randint(85, 100)
    pdu = send_command(day.air, session, stranger, day.implant.name, day.implant.bonds[stranger],
                       bytes([OPCODE_SET_LOWER_RATE, new_rate]))
    applied = day.implant.receive_command(day.air, stranger, session, pdu)
    return {"event": "malicious_command", "device": stranger, "applied": applied, "lower_rate_bpm": new_rate}


def replay(day: Day) -> dict:
    """Re-sends a recorded clinic command, pretending to be the clinic programmer."""
    old = day.recorded_clinic_command
    if old is None:
        return {"event": "replay", "applied": False, "note": "nothing recorded to replay"}
    session = day.next_session()
    day.implant.accept_connection(day.air, CLINIC, session)   # spoofed clinic address
    start_encryption(day.air, session, CLINIC, day.implant.name)  # new session = new key
    copy = PDU(old.phase, old.name, CLINIC, old.payload, old.in_the_clear, session)
    day.air.capture(copy)
    applied = day.implant.receive_command(day.air, CLINIC, session, copy)
    return {"event": "replay", "applied": applied}


ATTACKS = {
    "passive_recording": passive_recording,
    "fake_pairing": fake_pairing,
    "battery_drain": battery_drain,
    "malicious_command": malicious_command,
    "replay": replay,
    "stealthy_drain": stealthy_drain,
}
