"""
real_heart.py
=============
Tests the detectors with REAL heart rates instead of invented ones.

The synthetic patients of dataset.py have heart rates drawn from simple
random rules, so they may vary less (or more) from day to day than real
people do. A detector that learned "your normal" could then look better
than it is, mainly with fewer false alarms.

Public heart-rate data from people with pacemakers, day by day for months,
does not exist as far as we could find. So this module uses public data
from wrist wearables (Fitbit) of ordinary volunteers:

  - Fitabase / Amazon Mechanical Turk Fitbit data (Furberg et al., 2016):
    about 30 people, March-May 2016, heart rate every few seconds for some
    of them. CC0.
  - PMData (Thambawita et al., 2020): 16 people, about 5 months in
    2019-2020, Fitbit Versa 2, heart rate every 5 seconds. CC BY 4.0.

How the real data is used:
  1. raw samples -> 1-minute averages -> one row per person per day:
     average, minimum and maximum of the minute averages. Days with less
     than `min_minutes` of data (watch not worn) are skipped.
  2. each simulated patient gets one real person's days, in order. The
     radio counts, battery, attacks and clinic visits stay simulated.
  3. the pacemaker rule of telemetry.py is applied on top: the heart is
     never allowed below the current lower-rate setting, so a malicious
     command that raises the lower rate still shows in the heart rate,
     exactly as in the synthetic data.

Limits: these volunteers do not have pacemakers, the wrist sensor is noisier
than an implant, and a pacemaker patient's own rhythm may vary differently.
The test answers one question: with real day-to-day variation, does the
per-patient AI raise many more false alarms?
"""
import csv
import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from latticeheart.attacks.active_attacks import ATTACKS
from latticeheart.detection.dataset import build_dataset
from latticeheart.detection.detectors import PatientBaseline, compare_detectors

LABELS = ["normal", *ATTACKS]
HEART_COLUMNS = ("heart_rate_avg_bpm", "heart_rate_min_bpm", "heart_rate_max_bpm")


def daily_heart_rate(samples, min_minutes: int = 600) -> dict[str, list[dict]]:
    """
    Turns raw (person, datetime, bpm) samples into one row per person per
    day: average, minimum and maximum of the 1-minute averages.
    Days with fewer than `min_minutes` minutes of data are dropped.
    Returns {person: [ {"date", "avg", "min", "max", "minutes"}, ... ]} in date order.
    """
    minutes: dict[tuple, list[float]] = defaultdict(list)
    for person, when, bpm in samples:
        if 25 <= bpm <= 230:   # drop sensor glitches
            minutes[(person, when.date(), when.hour, when.minute)].append(bpm)
    per_day: dict[tuple, list[float]] = defaultdict(list)
    for (person, date, _, _), values in minutes.items():
        per_day[(person, date)].append(sum(values) / len(values))
    out: dict[str, list[dict]] = defaultdict(list)
    for (person, date), values in sorted(per_day.items()):
        if len(values) >= min_minutes:
            out[person].append({"date": date.isoformat(), "avg": round(sum(values) / len(values)),
                                "min": round(min(values)), "max": round(max(values)), "minutes": len(values)})
    return dict(out)


def fitbit_samples(paths):
    """Reads Fitabase heartrate_seconds_merged.csv files: Id, Time (m/d/Y h:m:s AM), Value."""
    for path in paths:
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                yield row["Id"], datetime.strptime(row["Time"], "%m/%d/%Y %I:%M:%S %p"), int(row["Value"])


def pmdata_samples(folder):
    """Reads PMData participant folders: pXX/fitbit/heart_rate.json, with dateTime and value.bpm."""
    for path in sorted(Path(folder).glob("p*/fitbit/heart_rate.json")):
        person = path.parent.parent.name
        with open(path) as f:
            for item in json.load(f):
                yield person, datetime.strptime(item["dateTime"], "%Y-%m-%d %H:%M:%S"), int(item["value"]["bpm"])


def apply_real_heart_rate(rows: list[dict], person_days: list[dict]) -> list[dict]:
    """
    Returns copies of one simulated patient's rows with the heart rate taken
    from a real person's days (day 1 -> their first day, and so on). The
    pacemaker floor is applied: the minimum never goes below the lower-rate
    setting of that day, and the average stays a little above it.
    """
    if len(person_days) < len(rows):
        raise ValueError("the person has fewer real days than the simulated patient")
    out = []
    for row, real in zip(rows, person_days):
        lower = row["lower_rate_bpm"]
        avg, minimum, maximum = real["avg"], real["min"], real["max"]
        if minimum < lower:
            minimum = lower
            avg = max(avg, lower + 2)
            maximum = max(maximum, avg + 25)
        new = dict(row)
        new.update(heart_rate_avg_bpm=avg, heart_rate_min_bpm=minimum, heart_rate_max_bpm=maximum)
        out.append(new)
    return out


def day_to_day_spread(values: list[float]) -> float:
    """Robust spread of a list (MAD x 1.4826), the same measure the per-patient AI uses."""
    median = statistics.median(values)
    return statistics.median(abs(v - median) for v in values) * 1.4826


def _ai_false_alarm_columns(decisions) -> dict[str, int]:
    """Counts, on normal days, which column caused each false alarm of the per-patient AI."""
    counts: dict[str, int] = defaultdict(int)
    for row, (alert, reason) in decisions:
        if alert and row["label"] == "normal":
            counts[reason.split(" is ")[0]] += 1
    return dict(counts)


def real_heart_experiment(people: dict[str, list[dict]], baseline_days: int, min_test_days: int = 14,
                          seed: int = 1, pairing_open: bool = True, copies: int = 4) -> dict:
    """
    Runs the three detectors twice on the same simulated patients: once with
    their invented heart rates and once with real people's heart rates.

    Keeps the people with at least `baseline_days + min_test_days` good days.
    Each real person is given to `copies` x 2 simulated patients with
    different simulated attacks (more attack days to count): patient p gets
    real person (p - 1) mod N. The training half and the test half therefore
    use the same N people. That is fine for the per-patient AI, which only
    learns from its own patient; the global model is slightly favoured.
    """
    keep = {p: d for p, d in sorted(people.items()) if len(d) >= baseline_days + min_test_days}
    if len(keep) < 2:
        raise ValueError(f"need at least 2 people with {baseline_days + min_test_days} good days")
    names = list(keep)
    days = min(len(d) for d in keep.values())
    synthetic = build_dataset(2 * copies * len(names), days, seed=seed, pairing_open=pairing_open)
    by_patient: dict[int, list[dict]] = defaultdict(list)
    for row in synthetic:
        by_patient[row["patient"]].append(row)
    real_rows = []
    assignment = {}
    for patient in sorted(by_patient):
        person = names[(patient - 1) % len(names)]
        assignment[patient] = person
        real_rows += apply_real_heart_rate(by_patient[patient], keep[person])

    results = {}
    for label, rows in (("invented heart rate", synthetic), ("real heart rate", real_rows)):
        comparison = compare_detectors(rows, LABELS, baseline_days=baseline_days)
        ai = comparison["decisions"][PatientBaseline.name]
        results[label] = {
            "results": comparison["results"],
            "ai_false_alarm_columns": _ai_false_alarm_columns(ai),
            "test_days": comparison["test_rows"],
        }

    spread = {"invented": {}, "real": {}, "real_before_floor": {}}
    for col in ("heart_rate_avg_bpm", "heart_rate_min_bpm"):
        for label, rows in (("invented", synthetic), ("real", real_rows)):
            per_patient = []
            for patient in sorted(by_patient):
                values = [r[col] for r in rows if r["patient"] == patient and r["label"] == "normal"
                          and not r["clinic_visit"]]
                per_patient.append(day_to_day_spread(values))
            spread[label][col] = round(statistics.mean(per_patient), 2)
        key = "avg" if col == "heart_rate_avg_bpm" else "min"
        spread["real_before_floor"][col] = round(statistics.mean(
            day_to_day_spread([d[key] for d in keep[p][:days]]) for p in names), 2)

    return {"people": len(names), "patients": len(by_patient), "days_per_patient": days, "baseline_days": baseline_days,
            "assignment": assignment, "real_days": {p: len(d) for p, d in keep.items()},
            "mean_spread_bpm": spread, "runs": results}


def heart_only_check(people: dict[str, list[dict]], baseline_days: int, lower_rate: int = 50,
                     thresholds: tuple[float, ...] = (4.0, 5.0, 6.0)) -> dict:
    """
    The simplest possible test, heart rate only: for each person, learn the
    median and spread of the daily average and minimum from the first
    `baseline_days` days (with the same minimum spread as the AI), then count
    the later days that are more than `threshold` spreads away. No attacks
    are added, so every alarm here is a false alarm.
    Returns one row per person and false alarms per person-year per threshold.
    """
    from latticeheart.detection.detectors import MIN_SCALE

    rows, totals = [], {t: 0 for t in thresholds}
    test_days = 0
    for person, days in sorted(people.items()):
        if len(days) <= baseline_days:
            continue
        floored = [{"avg": max(d["avg"], lower_rate + 2) if d["min"] < lower_rate else d["avg"],
                    "min": max(d["min"], lower_rate)} for d in days]
        learn, test = floored[:baseline_days], floored[baseline_days:]
        model = {}
        for key, col in (("avg", "heart_rate_avg_bpm"), ("min", "heart_rate_min_bpm")):
            values = [d[key] for d in learn]
            model[key] = (statistics.median(values), max(day_to_day_spread(values), MIN_SCALE[col]))
        scores = [max(abs(d[k] - model[k][0]) / model[k][1] for k in model) for d in test]
        alarms = {t: sum(s > t for s in scores) for t in thresholds}
        for t in thresholds:
            totals[t] += alarms[t]
        test_days += len(test)
        rows.append({"person": person, "test_days": len(test), "usual_avg": model["avg"][0],
                     "spread_avg": round(model["avg"][1], 1), "usual_min": model["min"][0],
                     "spread_min": round(model["min"][1], 1), "worst_score": round(max(scores), 1),
                     "alarms": alarms})
    per_year = {t: round(totals[t] / max(1, test_days) * 365, 1) for t in thresholds}
    return {"baseline_days": baseline_days, "lower_rate": lower_rate, "people": rows, "test_days": test_days,
            "false_alarms_per_person_year": per_year}


DAILY_COLUMNS = ["person", "date", "avg", "min", "max", "minutes"]


def save_daily(people: dict[str, list[dict]], path) -> None:
    """Writes the daily summaries (one row per person per day) to a small CSV."""
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=DAILY_COLUMNS)
        writer.writeheader()
        for person, days in sorted(people.items()):
            for d in days:
                writer.writerow({"person": person, **d})


def load_daily(path) -> dict[str, list[dict]]:
    """Reads a CSV written by save_daily()."""
    out: dict[str, list[dict]] = defaultdict(list)
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            out[row["person"]].append({"date": row["date"], "avg": int(row["avg"]), "min": int(row["min"]),
                                       "max": int(row["max"]), "minutes": int(row["minutes"])})
    return dict(out)
