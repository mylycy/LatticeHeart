"""Tests for the Phase 4 attacks and the labeled dataset."""
import random

from latticeheart.attacks.active_attacks import ATTACKS, CLINIC, Day, clinic_setup
from latticeheart.detection.dataset import COLUMNS, build_dataset
from latticeheart.devices import Air, Implant
from latticeheart.detection.monitor import radio_features


def fresh_day(**implant_options) -> Day:
    """Builds an implant already set up by the clinic, ready for an attack."""
    day = Day(implant=Implant(seed=1, **implant_options), air=Air(), rng=random.Random(1))
    clinic_setup(day)
    day.air = Air()
    return day


def test_passive_recording_sends_nothing():
    """A silent recorder puts no packet on the air."""
    day = fresh_day()
    ATTACKS["passive_recording"](day)
    assert day.air.delivered.pdus == []


def test_fake_pairing_creates_a_bond_when_pairing_is_open():
    """With open pairing, a stranger ends up bonded."""
    day = fresh_day()
    result = ATTACKS["fake_pairing"](day)
    assert result["bonded"] and result["device"] in day.implant.bonds


def test_closed_pairing_blocks_fake_pairing_and_malicious_command():
    """With closed pairing, neither works and the setting stays the same."""
    day = fresh_day(pairing_open=False)
    rate = day.implant.lower_rate_bpm
    assert not ATTACKS["fake_pairing"](day)["bonded"]
    assert not ATTACKS["malicious_command"](day)["applied"]
    assert day.implant.lower_rate_bpm == rate


def test_battery_drain_costs_battery():
    """Thousands of connections cost more than half a percent of battery."""
    day = fresh_day()
    result = ATTACKS["battery_drain"](day)
    assert result["battery_lost_percent"] > 0.5


def test_malicious_command_changes_setting():
    """With open pairing, the attacker's setting is applied."""
    day = fresh_day()
    result = ATTACKS["malicious_command"](day)
    assert result["applied"] and day.implant.lower_rate_bpm == result["lower_rate_bpm"]


def test_replay_is_rejected_by_integrity_check():
    """A replayed packet fails the integrity check and changes nothing."""
    day = fresh_day()
    rate = day.implant.lower_rate_bpm
    assert not ATTACKS["replay"](day)["applied"]
    assert day.implant.lower_rate_bpm == rate
    assert radio_features(day.air.delivered.pdus, day.implant.name, "Guardian", CLINIC)["radio_failed_encryptions"] == 1


def test_dataset_has_all_labels_and_columns():
    """Every attack type appears, and every row has every column."""
    rows = build_dataset(patients=5, days=120, attack_rate=0.2, seed=3)
    assert len(rows) == 600
    assert set(rows[0]) == set(COLUMNS)
    assert {r["label"] for r in rows} == {"normal", *ATTACKS}


def test_malicious_days_show_the_changed_setting():
    """On a successful malicious day, the night's reading shows the new high lower rate."""
    rows = build_dataset(patients=5, days=120, attack_rate=0.2, seed=3)
    for row in rows:
        if row["label"] == "malicious_command" and row["attack_applied"]:
            assert row["lower_rate_changed"] == 1 and row["lower_rate_bpm"] >= 85


def test_replay_with_nothing_recorded_does_nothing():
    """Without an earlier clinic command to copy, there is nothing to replay."""
    day = Day(implant=Implant(seed=1), air=Air(), rng=random.Random(1))
    assert ATTACKS["replay"](day) == {"event": "replay", "applied": False, "note": "nothing recorded to replay"}


def test_stealthy_drain_stays_under_twenty_connections():
    """The stealthy drain always stays below the rules' limit of 20."""
    for seed in range(20):
        day = fresh_day()
        day.rng = random.Random(seed)
        assert 12 <= ATTACKS["stealthy_drain"](day)["connections"] < 20


def test_no_attacks_on_clinic_days():
    """Clinic days (scheduled or emergency) never carry an attack label."""
    rows = build_dataset(patients=5, days=200, attack_rate=0.3, seed=4)
    assert all(r["label"] == "normal" for r in rows if r["clinic_visit"])


def test_closed_pairing_dataset_never_applies_pairing_attacks():
    """With closed pairing, fake pairing and malicious commands never work."""
    rows = build_dataset(patients=5, days=120, attack_rate=0.3, seed=5, pairing_open=False)
    assert not any(r["attack_applied"] for r in rows if r["label"] in ("fake_pairing", "malicious_command"))


def test_write_csv_round_trip(tmp_path):
    """The CSV has a header with every column and one line per row."""
    import csv
    from latticeheart.detection.dataset import write_csv
    rows = build_dataset(patients=1, days=10, seed=6)
    path = tmp_path / "d.csv"
    write_csv(rows, str(path))
    with open(path, newline="") as f:
        read = list(csv.DictReader(f))
    assert len(read) == 10 and list(read[0]) == COLUMNS


def test_radio_features_ignore_the_guardians_own_traffic():
    """Only other devices count; the Guardian and the implant itself are not "unknown"."""
    from latticeheart.core.protocol import PDU
    pdus = [PDU("x", "CONNECT_IND", "Guardian", b"", True), PDU("x", "CONNECT_IND", "Unknown-1", b"", True),
            PDU("x", "CONNECT_IND", CLINIC, b"", True), PDU("x", "Data", "Implant", b"", False)]
    features = radio_features(pdus, "Implant", "Guardian", CLINIC)
    assert features["radio_connect_requests"] == 2
    assert features["radio_unknown_devices"] == 1 and features["radio_clinic_packets"] == 1
