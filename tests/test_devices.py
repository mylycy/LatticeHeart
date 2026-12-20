"""Tests for the device objects: Implant, Guardian, Phone, Hospital, Air and Shield."""
import random

import pytest

from latticeheart import crypto
from latticeheart.attacker import QuantumAttacker
from latticeheart.devices import Air, Guardian, Hospital, Implant, Phone, Shield
from latticeheart.protocol import QuantumOracle
from latticeheart.scenarios import guardian_full_night, scenario_d_shield


def make_world(effectiveness: float):
    oracle, air, implant, hospital = QuantumOracle(), Air(), Implant(seed=3), Hospital()
    guardian = Guardian(hospital.encapsulation_key, Shield(implant.name, effectiveness, random.Random(0)))
    guardian.pair_with_implant(air, implant, oracle)
    return oracle, air, implant, hospital, guardian


def test_guardian_is_read_only():
    *_, guardian = make_world(0.0)
    assert Guardian.READ_ONLY
    with pytest.raises(PermissionError):
        guardian.send_command("set_pacing_rate", 120)


def test_implant_refuses_unbonded_reader():
    _, air, implant, *_ = make_world(0.0)
    with pytest.raises(PermissionError):
        implant.serve_reading(air, "Stranger", 1, 1)


def test_hospital_gets_exact_readings_and_phone_cannot_open():
    result = guardian_full_night(seed=5, days=2, shield_effectiveness=0.0)
    assert result["hospital_received"] == result["sent"]
    other_hospital = Hospital()  # someone with a different key, like the phone
    with pytest.raises(Exception):
        other_hospital.receive(crypto.seal(Hospital().encapsulation_key, b"x"))


def test_shield_off_after_each_exchange():
    _, air, implant, _, guardian = make_world(1.0)
    guardian.nightly_exchange(air, implant, 1)
    assert not guardian.shield.active
    assert guardian.shield.activations == 2  # pairing + one night


def test_perfect_shield_hides_everything_from_the_implant():
    oracle, air, implant, _, guardian = make_world(1.0)
    guardian.nightly_exchange(air, implant, 1, seal=False)
    assert all(p.sender == guardian.name for p in air.recorded.pdus)
    report = QuantumAttacker(oracle).attack_radio(air.recorded, guardian.name, implant.name)
    assert not report.ltk_recovered and report.nights_read == 0


def test_no_shield_attacker_reads_every_night():
    result = guardian_full_night(seed=5, days=3, shield_effectiveness=0.0)
    assert result["attack"].ltk_recovered
    assert result["attack"].readings == result["sent"]
    assert result["attack"].sealed_packets_opened == 0


def test_scenario_d_stronger_shield_never_exposes_more():
    rows = scenario_d_shield(levels=(0.0, 0.5, 1.0), trials=100, nights=3)["rows"]
    broken = [r["pairings_broken_percent"] for r in rows]
    assert broken[0] == 100.0 and broken[-1] == 0.0
    assert broken[0] >= broken[1] >= broken[2]


def test_ml_kem_seal_round_trip():
    hospital = Hospital()
    packet = crypto.seal(hospital.encapsulation_key, b"telemetry")
    assert len(packet) == 1088 + 12 + len(b"telemetry") + 16
    assert crypto.open_sealed(hospital._decapsulation_key, packet) == b"telemetry"
