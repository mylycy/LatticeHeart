"""Tests for the real heart-rate experiment, with small made-up samples."""
import json
from datetime import datetime, timedelta

import pytest

from latticeheart.detection.real_heart import (
    apply_real_heart_rate, daily_heart_rate, day_to_day_spread, fitbit_samples, heart_only_check, load_daily,
    pmdata_samples, real_heart_experiment, save_daily,
)


def fake_people(people: int = 3, days: int = 40, jump_on: int | None = None) -> dict:
    """Daily summaries for a few made-up people; `jump_on` adds one very unusual day."""
    out = {}
    for p in range(people):
        rows = []
        for d in range(days):
            avg = 70 + p + (d % 3)
            if d == jump_on:
                avg += 40
            rows.append({"date": f"2020-01-{d + 1:02d}" if d < 31 else f"2020-02-{d - 30:02d}",
                         "avg": avg, "min": 55 + (d % 2), "max": 120, "minutes": 1000})
        out[f"p{p:02d}"] = rows
    return out


def test_daily_heart_rate_uses_minute_averages_and_skips_short_days():
    """Samples become minute averages; a day with too few minutes is dropped; glitches are ignored."""
    start = datetime(2020, 1, 1)
    samples = [("a", start + timedelta(minutes=m), 60 + (m % 2) * 10) for m in range(700)]
    samples += [("a", start + timedelta(minutes=5, seconds=30), 300)]          # glitch, ignored
    samples += [("a", datetime(2020, 1, 2, 8, m), 80) for m in range(30)]     # only 30 minutes that day
    days = daily_heart_rate(samples, min_minutes=600)
    assert list(days) == ["a"] and len(days["a"]) == 1
    assert days["a"][0] == {"date": "2020-01-01", "avg": 65, "min": 60, "max": 70, "minutes": 700}


def test_readers_parse_fitbit_and_pmdata(tmp_path):
    """Both file formats give (person, datetime, bpm)."""
    fitbit = tmp_path / "hr.csv"
    fitbit.write_text("Id,Time,Value\n123,4/1/2016 7:54:05 PM,93\n")
    assert list(fitbit_samples([fitbit])) == [("123", datetime(2016, 4, 1, 19, 54, 5), 93)]
    folder = tmp_path / "p01" / "fitbit"
    folder.mkdir(parents=True)
    (folder / "heart_rate.json").write_text(json.dumps(
        [{"dateTime": "2019-11-01 00:00:05", "value": {"bpm": 68, "confidence": 2}}]))
    assert list(pmdata_samples(tmp_path)) == [("p01", datetime(2019, 11, 1, 0, 0, 5), 68)]


def test_save_and_load_daily_round_trip(tmp_path):
    """The daily CSV keeps every value."""
    people = fake_people(2, 5)
    path = tmp_path / "daily.csv"
    save_daily(people, path)
    assert load_daily(path) == people


def test_pacemaker_floor_is_applied():
    """A real minimum below the lower rate is lifted to it, and the average stays above it."""
    row = {"lower_rate_bpm": 90, "heart_rate_avg_bpm": 0, "heart_rate_min_bpm": 0, "heart_rate_max_bpm": 0}
    real = [{"avg": 70, "min": 55, "max": 100}]
    new = apply_real_heart_rate([row], real)[0]
    assert new["heart_rate_min_bpm"] == 90 and new["heart_rate_avg_bpm"] == 92 and new["heart_rate_max_bpm"] == 117
    with pytest.raises(ValueError):
        apply_real_heart_rate([row, row], real)


def test_heart_only_check_counts_an_unusual_day():
    """One day 40 bpm above normal is an alarm; ordinary days are not."""
    quiet = heart_only_check(fake_people(), baseline_days=20)
    assert quiet["false_alarms_per_person_year"][6.0] == 0.0
    jumpy = heart_only_check(fake_people(jump_on=30), baseline_days=20)
    assert all(row["alarms"][6.0] == 1 for row in jumpy["people"])
    assert day_to_day_spread([1, 1, 1]) == 0.0


def test_real_heart_experiment_runs_both_versions():
    """The same detectors run with invented and real heart rates; too little data is an error."""
    result = real_heart_experiment(fake_people(3, 40), baseline_days=20, min_test_days=10, copies=1)
    assert set(result["runs"]) == {"invented heart rate", "real heart rate"}
    assert result["patients"] == 6 and result["days_per_patient"] == 40
    assert set(result["mean_spread_bpm"]) == {"invented", "real", "real_before_floor"}
    with pytest.raises(ValueError):
        real_heart_experiment(fake_people(3, 20), baseline_days=20)
