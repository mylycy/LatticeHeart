"""Tests for the device objects: Implant, Guardian, Phone, Hospital, Air and Shield."""
import random

import pytest

from latticeheart.core import crypto
from latticeheart.attacks.quantum_attacker import QuantumAttacker
from latticeheart.devices import Air, Guardian, Hospital, Implant, Phone, Shield
from latticeheart.core.protocol import QuantumOracle
from latticeheart.experiments.scenarios import guardian_full_night, scenario_d_shield


def make_world(effectiveness: float):
    """Builds an implant, hospital and Guardian (already paired) with a shield of this strength."""
    oracle, air, implant, hospital = QuantumOracle(), Air(), Implant(seed=3), Hospital()
    guardian = Guardian(hospital.encapsulation_key, Shield(implant.name, effectiveness, random.Random(0)))
    guardian.pair_with_implant(air, implant, oracle)
    return oracle, air, implant, hospital, guardian


def test_guardian_is_read_only():
    """Any attempt to send a command through the Guardian is refused."""
    *_, guardian = make_world(0.0)
    assert Guardian.READ_ONLY
    with pytest.raises(PermissionError):
        guardian.send_command("set_pacing_rate", 120)


def test_implant_refuses_unbonded_reader():
    """Telemetry is only sent to bonded devices."""
    _, air, implant, *_ = make_world(0.0)
    with pytest.raises(PermissionError):
        implant.serve_reading(air, "Stranger", 1, 1)


def test_hospital_gets_exact_readings_and_phone_cannot_open():
    """The hospital reads exactly what the implant measured; another key cannot open it."""
    result = guardian_full_night(seed=5, days=2, shield_effectiveness=0.0)
    assert result["hospital_received"] == result["sent"]
    other_hospital = Hospital()  # someone with a different key, like the phone
    with pytest.raises(Exception):
        other_hospital.receive(crypto.seal(Hospital().encapsulation_key, b"x"))


def test_shield_off_after_each_exchange():
    """The shield is never left on after an exchange (a safety rule)."""
    _, air, implant, _, guardian = make_world(1.0)
    guardian.nightly_exchange(air, implant, 1)
    assert not guardian.shield.active
    assert guardian.shield.activations == 2  # pairing + one night


def test_perfect_shield_hides_everything_from_the_implant():
    """With a 100% shield the spy records nothing the implant sends, so it gets no key."""
    oracle, air, implant, _, guardian = make_world(1.0)
    guardian.nightly_exchange(air, implant, 1, seal=False)
    assert all(p.sender == guardian.name for p in air.recorded.pdus)
    report = QuantumAttacker(oracle).attack_radio(air.recorded, guardian.name, implant.name)
    assert not report.ltk_recovered and report.nights_read == 0


def test_no_shield_attacker_reads_every_night():
    """Without a shield the attacker reads every night, but never the sealed uploads."""
    result = guardian_full_night(seed=5, days=3, shield_effectiveness=0.0)
    assert result["attack"].ltk_recovered
    assert result["attack"].readings == result["sent"]
    assert result["attack"].sealed_packets_opened == 0


def test_scenario_d_stronger_shield_never_exposes_more():
    """A stronger shield never breaks more pairings than a weaker one."""
    rows = scenario_d_shield(levels=(0.0, 0.5, 1.0), trials=100, nights=3)["rows"]
    broken = [r["pairings_broken_percent"] for r in rows]
    assert broken[0] == 100.0 and broken[-1] == 0.0
    assert broken[0] >= broken[1] >= broken[2]


def test_ml_kem_seal_round_trip():
    """A sealed packet has the expected size and opens with the hospital's key."""
    hospital = Hospital()
    packet = crypto.seal(hospital.encapsulation_key, b"telemetry")
    assert len(packet) == 1088 + 12 + len(b"telemetry") + 16
    assert crypto.open_sealed(hospital._decapsulation_key, packet) == b"telemetry"


def test_shield_effectiveness_must_be_between_0_and_1():
    """A shield cannot block more than every packet or fewer than none."""
    with pytest.raises(ValueError):
        Shield("Implant", 1.5, random.Random(0))


def test_shield_only_blocks_the_protected_device_while_on():
    """It ignores other senders and does nothing when off."""
    from latticeheart.core.protocol import PDU
    shield = Shield("Implant", 1.0, random.Random(0))
    implant_pdu, other_pdu = PDU("p", "n", "Implant", b"x", True), PDU("p", "n", "Guardian", b"x", True)
    assert not shield.blocks(implant_pdu)
    shield.on()
    assert shield.blocks(implant_pdu) and not shield.blocks(other_pdu)


def test_guardian_must_pair_before_reading():
    """A night read without a bond is an error."""
    hospital = Hospital()
    with pytest.raises(RuntimeError):
        Guardian(hospital.encapsulation_key).nightly_exchange(Air(), Implant(seed=1), 1)


def test_guardian_without_shield_still_works():
    """The shield is optional: without it, everything is simply recorded."""
    oracle, air, implant, hospital = QuantumOracle(), Air(), Implant(seed=2), Hospital()
    guardian = Guardian(hospital.encapsulation_key)
    guardian.pair_with_implant(air, implant, oracle)
    packet = guardian.nightly_exchange(air, implant, 1)
    assert hospital.receive(packet) == guardian.last_reading
    assert air.jammed == [] and len(air.recorded.pdus) == len(air.delivered.pdus)


def test_closed_pairing_refuses_strangers_but_allows_clinic_mode():
    """With pairing closed, only clinic-mode pairing works; the refusal is visible on the air."""
    air, implant = Air(), Implant(seed=1, pairing_open=False)
    with pytest.raises(PermissionError):
        implant.accept_pairing(air, "Stranger")
    assert air.find("Pairing Failed", "Implant").in_the_clear
    implant.accept_pairing(air, "Clinic", clinic_mode=True)
    assert "Clinic" in implant.bonds and "Clinic" in implant.programmers


def test_only_clinic_can_program_when_bonded_devices_cannot():
    """bonded_devices_can_program=False still lets the clinic programmer change settings."""
    from latticeheart.attacks.active_attacks import ATTACKS, Day, clinic_setup
    day = Day(Implant(seed=1, bonded_devices_can_program=False), Air(), random.Random(3))
    clinic_setup(day)
    assert day.implant.programmers == {"Clinic"}
    assert all(p.name != "LL_REJECT" for p in day.air.delivered.pdus)  # the clinic's command was accepted
    rate = day.implant.lower_rate_bpm
    result = ATTACKS["malicious_command"](day)
    assert result["applied"] is False and day.implant.lower_rate_bpm == rate


def test_every_connection_costs_battery():
    """Each answered connection adds a small, fixed battery cost."""
    implant = Implant(seed=1)
    for session in range(10):
        implant.accept_connection(Air(), "Stranger", session)
    assert implant.extra_drain_percent == pytest.approx(10 * Implant.BATTERY_COST_PER_CONNECTION)


def test_phone_upload_empties_its_bag():
    """After an upload the phone carries nothing, and it kept a copy of what it sent."""
    hospital = Hospital()
    phone = Phone()
    reading = guardian_full_night(seed=1, days=1, shield_effectiveness=0.0)["sent"][0]
    phone.carry(crypto.seal(hospital.encapsulation_key, reading.to_bytes()))
    assert phone.upload_to(hospital) == [reading]
    assert phone.carried == [] and len(phone.uploaded) == 1


def test_attacker_cannot_open_sealed_packets_even_when_it_tries():
    """The attacker really tries to open each packet with a key of its own: none open."""
    result = guardian_full_night(seed=2, days=2, shield_effectiveness=0.0)
    assert result["attack"].sealed_packets_recorded == 2
    assert result["attack"].sealed_packets_opened == 0


def test_unknown_spy_model_is_refused():
    """Only the three documented spy models exist."""
    with pytest.raises(ValueError):
        Shield("Implant", 0.9, random.Random(0), spy="lucky")


def test_every_spy_model_loses_the_same_share_of_packets_on_average():
    """Fair comparison: about 90% of implant packets are lost in all three models."""
    from latticeheart.core.protocol import PDU
    from latticeheart.devices.air import SPY_MODELS
    pdu = PDU("p", "n", "Implant", b"x", True)
    rng = random.Random(5)
    for spy in SPY_MODELS:
        lost = total = 0
        for _ in range(2000):                      # 2000 spies...
            shield = Shield("Implant", 0.9, rng, spy=spy)
            for _ in range(3):                     # ...3 exchanges each, 2 packets per exchange
                shield.on()
                lost += shield.blocks(pdu) + shield.blocks(pdu)
                total += 2
                shield.off()
        assert 0.87 < lost / total < 0.93, spy


def test_per_exchange_spy_gets_all_or_nothing_of_one_exchange():
    """Within one exchange the per_exchange spy's luck does not change."""
    from latticeheart.core.protocol import PDU
    pdu = PDU("p", "n", "Implant", b"x", True)
    shield = Shield("Implant", 0.5, random.Random(1), spy="per_exchange")
    for _ in range(50):
        shield.on()
        assert len({shield.blocks(pdu) for _ in range(10)}) == 1
        shield.off()


def test_fixed_position_spy_never_changes_its_luck():
    """A spy in a fixed spot is either always jammed or never jammed."""
    from latticeheart.core.protocol import PDU
    pdu = PDU("p", "n", "Implant", b"x", True)
    for seed in range(20):
        shield = Shield("Implant", 0.5, random.Random(seed), spy="fixed_position")
        seen = set()
        for _ in range(10):
            shield.on()
            seen.add(shield.blocks(pdu))
            shield.off()
        assert len(seen) == 1


def test_scenario_e_grouped_losses_expose_more_patients():
    """Same 90% shield: the fixed spy breaks about 10% of pairings and reads those patients' every night."""
    from latticeheart.experiments.scenarios import scenario_e_spy_position
    row = scenario_e_spy_position(levels=(0.9,), trials=400, nights=3)["rows"][0]
    independent, per_exchange, fixed = row["independent"], row["per_exchange"], row["fixed_position"]
    assert independent["pairings_broken_percent"] < per_exchange["pairings_broken_percent"]
    assert 6 <= fixed["pairings_broken_percent"] <= 14
    assert fixed["nights_read_percent"] == fixed["pairings_broken_percent"]   # all nights or none
    assert per_exchange["nights_read_percent"] < fixed["nights_read_percent"]
