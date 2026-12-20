"""Tests for the Phase 5 detectors."""
import pytest

from latticeheart.detection.dataset import FEATURE_COLUMNS, build_dataset
from latticeheart.detection.detectors import GlobalForest, PatientBaseline, RuleDetector


def quiet_day(**changes) -> dict:
    """An ordinary day with nothing unusual; pass changes to add a signal."""
    row = {col: 0 for col in FEATURE_COLUMNS}
    row.update(battery_drop=0.03, heart_rate_avg_bpm=70, heart_rate_min_bpm=58, pacing_percent=30,
               lead_impedance_ohms=600, guardian_in_range=1)
    row.update(changes)
    return row


def test_rules_fire_on_pairing_and_stay_quiet_in_clinic_mode():
    """Rules alert on an unknown pairing, except on clinic days."""
    rules = RuleDetector()
    assert rules.check(quiet_day(radio_pairing_requests=1))[0]
    assert not rules.check(quiet_day(radio_pairing_requests=1, clinic_visit=1))[0]
    assert not rules.check(quiet_day())[0]


def test_rules_miss_a_drain_just_under_their_threshold():
    """15 connections stay under the 20-connection rule."""
    assert not RuleDetector().check(quiet_day(radio_connect_requests=15, radio_unknown_devices=1))[0]


def test_patient_baseline_catches_what_rules_miss_and_ignores_one_harmless_connection():
    """The personal model flags 15 connections but not a single harmless one."""
    model = PatientBaseline().fit([quiet_day() for _ in range(30)])
    assert model.check(quiet_day(radio_connect_requests=15, radio_unknown_devices=1))[0]
    assert not model.check(quiet_day(radio_connect_requests=1, radio_unknown_devices=1))[0]


def test_patient_baseline_relearns_after_clinic_visit():
    """After a clinic visit the model learns the new normal for heart rate and pacing."""
    model = PatientBaseline().fit([quiet_day() for _ in range(30)])
    model.observe(quiet_day(clinic_visit=1))           # doctor raised the lower rate
    changed = quiet_day(pacing_percent=80, heart_rate_min_bpm=65)
    assert not model.check(changed)[0]                 # masked while re-learning
    for _ in range(PatientBaseline.RELEARN_DAYS):
        model.observe(changed)
    assert not model.check(changed)[0]                 # the new normal
    assert model.check(quiet_day(pacing_percent=30, heart_rate_min_bpm=65))[0]


def test_patient_baseline_is_tiny():
    """The personal model fits in 128 bytes."""
    assert PatientBaseline().size_bytes() <= 128


def test_global_forest_trains_and_scores():
    """The Isolation Forest trains and scores days; it is much bigger."""
    rows = build_dataset(patients=3, days=60, seed=2)
    forest = GlobalForest().fit(rows)
    decisions = forest.check_many(rows[:10])
    assert len(decisions) == 10 and forest.size_bytes() > 10_000


def test_each_rule_fires_on_its_own_signal():
    """Every hand-written rule catches the event it was written for."""
    rules = RuleDetector()
    signals = [dict(radio_pairing_requests=1), dict(radio_connect_requests=25), dict(radio_commands=1),
               dict(radio_failed_encryptions=1), dict(lower_rate_changed=1), dict(battery_drop=1.0)]
    for signal in signals:
        alert, reason = rules.check(quiet_day(**signal))
        assert alert and reason


def test_rules_ignore_normal_battery_noise():
    """A 0.6% drop is within the normal day-to-day noise, so no alert."""
    assert not RuleDetector().check(quiet_day(battery_drop=0.6))[0]


def test_patient_baseline_explains_its_alert():
    """The reason names the column that looked wrong."""
    model = PatientBaseline().fit([quiet_day() for _ in range(30)])
    alert, reason = model.check(quiet_day(radio_failed_encryptions=1))
    assert alert and reason.startswith("radio_failed_encryptions")


def test_patient_baseline_stays_quiet_in_clinic_mode():
    """On clinic days even a big change is expected."""
    model = PatientBaseline().fit([quiet_day() for _ in range(30)])
    assert model.check(quiet_day(lower_rate_changed=1, clinic_visit=1)) == (False, "clinic mode")


def test_global_forest_needs_normal_days():
    """Training on attack days only is refused with a clear message."""
    with pytest.raises(ValueError):
        GlobalForest().fit([quiet_day(label="replay")])


def test_global_forest_handles_an_empty_list():
    """Scoring zero days returns zero decisions."""
    forest = GlobalForest().fit(build_dataset(patients=2, days=40, seed=1))
    assert forest.check_many([]) == []


def test_evaluate_counts_hits_and_false_alarms():
    """Detection rate per label and false alarms per patient-year are computed correctly."""
    from latticeheart.detection.detectors import evaluate
    normal = [({"label": "normal"}, i == 0) for i in range(365)]                 # 1 false alarm in a year
    attacks = [({"label": "replay", "guardian_in_range": 1}, True),
               ({"label": "replay", "guardian_in_range": 0}, False)]
    result = evaluate(normal + attacks, ["normal", "replay", "fake_pairing"])
    assert result["normal"]["false_alarms_per_patient_year"] == 1.0
    assert result["replay"]["percent"] == 50.0
    assert result["replay"]["near_guardian"] == 100.0 and result["replay"]["away_from_guardian"] == 0.0
    assert "fake_pairing" not in result


def test_compare_detectors_needs_enough_data():
    """One patient, or only baseline days, cannot be split into train and test."""
    from latticeheart.detection.detectors import compare_detectors
    with pytest.raises(ValueError):
        compare_detectors(build_dataset(patients=1, days=100), ["normal"])
    with pytest.raises(ValueError):
        compare_detectors(build_dataset(patients=2, days=60), ["normal"])


def test_compare_detectors_scores_all_three():
    """A small run returns results, sizes and timings for the three detectors."""
    from latticeheart.detection.detectors import compare_detectors
    out = compare_detectors(build_dataset(patients=4, days=120, attack_rate=0.2, seed=2), ["normal", "replay"])
    assert len(out["results"]) == len(out["model_size_bytes"]) == len(out["microseconds_per_day"]) == 3
    assert out["train_patients"] == 2 and out["test_rows"] == 2 * 60
