"""Tests for the Phase 5 detectors."""
from latticeheart.dataset import FEATURE_COLUMNS, build_dataset
from latticeheart.detection import GlobalForest, PatientBaseline, RuleDetector


def quiet_day(**changes) -> dict:
    row = {col: 0 for col in FEATURE_COLUMNS}
    row.update(battery_drop=0.03, heart_rate_avg_bpm=70, heart_rate_min_bpm=58, pacing_percent=30,
               lead_impedance_ohms=600, guardian_in_range=1)
    row.update(changes)
    return row


def test_rules_fire_on_pairing_and_stay_quiet_in_clinic_mode():
    rules = RuleDetector()
    assert rules.check(quiet_day(radio_pairing_requests=1))[0]
    assert not rules.check(quiet_day(radio_pairing_requests=1, clinic_visit=1))[0]
    assert not rules.check(quiet_day())[0]


def test_rules_miss_a_drain_just_under_their_threshold():
    assert not RuleDetector().check(quiet_day(radio_connect_requests=15, radio_unknown_devices=1))[0]


def test_patient_baseline_catches_what_rules_miss_and_ignores_one_harmless_connection():
    model = PatientBaseline().fit([quiet_day() for _ in range(30)])
    assert model.check(quiet_day(radio_connect_requests=15, radio_unknown_devices=1))[0]
    assert not model.check(quiet_day(radio_connect_requests=1, radio_unknown_devices=1))[0]


def test_patient_baseline_relearns_after_clinic_visit():
    model = PatientBaseline().fit([quiet_day() for _ in range(30)])
    model.observe(quiet_day(clinic_visit=1))           # doctor raised the lower rate
    changed = quiet_day(pacing_percent=80, heart_rate_min_bpm=65)
    assert not model.check(changed)[0]                 # masked while re-learning
    for _ in range(PatientBaseline.RELEARN_DAYS):
        model.observe(changed)
    assert not model.check(changed)[0]                 # the new normal
    assert model.check(quiet_day(pacing_percent=30, heart_rate_min_bpm=65))[0]


def test_patient_baseline_is_tiny():
    assert PatientBaseline().size_bytes() <= 128


def test_global_forest_trains_and_scores():
    rows = build_dataset(patients=3, days=60, seed=2)
    forest = GlobalForest().fit(rows)
    decisions = forest.check_many(rows[:10])
    assert len(decisions) == 10 and forest.size_bytes() > 10_000
