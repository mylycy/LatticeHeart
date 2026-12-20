"""Tests for the Phase 4 attacks and the labeled dataset."""
import random

from latticeheart.attacks import ATTACKS, CLINIC, Day, clinic_setup
from latticeheart.dataset import COLUMNS, build_dataset
from latticeheart.devices import Air, Implant
from latticeheart.monitor import radio_features


def fresh_day(**implant_options) -> Day:
    day = Day(implant=Implant(seed=1, **implant_options), air=Air(), rng=random.Random(1))
    clinic_setup(day)
    day.air = Air()
    return day


def test_passive_recording_sends_nothing():
    day = fresh_day()
    ATTACKS["passive_recording"](day)
    assert day.air.delivered.pdus == []


def test_fake_pairing_creates_a_bond_when_pairing_is_open():
    day = fresh_day()
    result = ATTACKS["fake_pairing"](day)
    assert result["bonded"] and result["device"] in day.implant.bonds


def test_closed_pairing_blocks_fake_pairing_and_malicious_command():
    day = fresh_day(pairing_open=False)
    rate = day.implant.lower_rate_bpm
    assert not ATTACKS["fake_pairing"](day)["bonded"]
    assert not ATTACKS["malicious_command"](day)["applied"]
    assert day.implant.lower_rate_bpm == rate


def test_battery_drain_costs_battery():
    day = fresh_day()
    result = ATTACKS["battery_drain"](day)
    assert result["battery_lost_percent"] > 0.5


def test_malicious_command_changes_setting():
    day = fresh_day()
    result = ATTACKS["malicious_command"](day)
    assert result["applied"] and day.implant.lower_rate_bpm == result["lower_rate_bpm"]


def test_replay_is_rejected_by_integrity_check():
    day = fresh_day()
    rate = day.implant.lower_rate_bpm
    assert not ATTACKS["replay"](day)["applied"]
    assert day.implant.lower_rate_bpm == rate
    assert radio_features(day.air.delivered.pdus, day.implant.name, "Guardian", CLINIC)["radio_failed_encryptions"] == 1


def test_dataset_has_all_labels_and_columns():
    rows = build_dataset(patients=5, days=120, attack_rate=0.2, seed=3)
    assert len(rows) == 600
    assert set(rows[0]) == set(COLUMNS)
    assert {r["label"] for r in rows} == {"normal", *ATTACKS}


def test_malicious_days_show_the_changed_setting():
    rows = build_dataset(patients=5, days=120, attack_rate=0.2, seed=3)
    for row in rows:
        if row["label"] == "malicious_command" and row["attack_applied"]:
            assert row["lower_rate_changed"] == 1 and row["lower_rate_bpm"] >= 85
