"""
run_detection.py
================
Phase 5: compares three detectors on the labeled dataset from Phase 4.

  1. builds the dataset (50 synthetic patients x 365 days)
  2. splits it: patients 1-25 train the global model; patients 26-50 are
     the test group. For each test patient, days 1-60 are the "baseline"
     period (the per-patient model learns them); days 61-365 are tested.
  3. runs the three detectors on the same test days
  4. prints detection per attack, false alarms per patient-year, model size,
     and a few example alerts with their reasons

Usage:
    python run_detection.py
    python run_detection.py --json detection.json
"""
import argparse
import json
import time

from latticeheart.attacks import ATTACKS
from latticeheart.dataset import build_dataset
from latticeheart.detection import GlobalForest, PatientBaseline, RuleDetector, evaluate

BASELINE_DAYS = 60
LABELS = ["normal", *ATTACKS]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--patients", type=int, default=50)
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--closed-pairing", action="store_true")
    parser.add_argument("--json", metavar="FILE")
    args = parser.parse_args()

    rows = build_dataset(args.patients, args.days, seed=args.seed, pairing_open=not args.closed_pairing)
    half = args.patients // 2
    train_patients = [r for r in rows if r["patient"] <= half]
    test_rows = [r for r in rows if r["patient"] > half and r["day"] > BASELINE_DAYS]
    print(f"STEP 1 - dataset: {len(rows)} days ({args.patients} synthetic patients x {args.days} days)")
    print(f"STEP 2 - split: patients 1-{half} train the global model; patients {half + 1}-{args.patients} are tested")
    print(f"         on days {BASELINE_DAYS + 1}-{args.days} ({len(test_rows)} days). Days 1-{BASELINE_DAYS} are each "
          f"test patient's baseline.\n")

    detectors = {}
    rules = RuleDetector()
    forest = GlobalForest().fit(train_patients)
    baselines = {}
    for patient in sorted({r["patient"] for r in test_rows}):
        own = [r for r in rows if r["patient"] == patient and r["day"] <= BASELINE_DAYS]
        baselines[patient] = PatientBaseline().fit(own)

    def run_baselines(days: list[dict]) -> list[tuple[bool, str]]:
        out = []
        for r in days:  # days are in order for each patient
            model = baselines[r["patient"]]
            out.append(model.check(r))
            model.observe(r)
        return out

    results, examples, timings = {}, {}, {}
    for name, run in (
        (rules.name, lambda days: [rules.check(r) for r in days]),
        (PatientBaseline.name, run_baselines),
        (forest.name, forest.check_many),
    ):
        start = time.perf_counter()
        decisions = [(r, *d) for r, d in zip(test_rows, run(test_rows))]
        timings[name] = (time.perf_counter() - start) / len(test_rows) * 1e6
        results[name] = evaluate([(r, alert) for r, alert, _ in decisions], LABELS)
        examples[name] = {}
        for r, alert, reason in decisions:
            key = r["label"] if alert else None
            if key and key not in examples[name]:
                examples[name][key] = f"patient {r['patient']} day {r['day']}: {reason}"
            if not alert and r["label"] not in ("normal", "passive_recording") and f"missed {r['label']}" not in examples[name]:
                examples[name][f"missed {r['label']}"] = f"patient {r['patient']} day {r['day']} (near Guardian: {bool(r['guardian_in_range'])}): {reason}"
        detectors[name] = {
            "Rules (MedMon-style)": rules.size_bytes(),
            "Per-patient baseline (AI)": PatientBaseline().size_bytes(),
            "Global Isolation Forest (AI)": forest.size_bytes(),
        }[name]

    print("STEP 3 - share of days with an alert (higher is better for attacks, lower for normal days)\n")
    names = list(results)
    print(f"  {'':20}" + "".join(f"{n:>30}" for n in names))
    for label in LABELS:
        cells = []
        for n in names:
            e = results[n].get(label)
            cells.append(f"{e['percent']:>29}%" if e else f"{'-':>30}")
        print(f"  {label:20}" + "".join(cells))
    print(f"  {'false alarms/year':20}" + "".join(f"{results[n]['normal']['false_alarms_per_patient_year']:>30}" for n in names))

    print("\n  Attacks that happened AWAY from the Guardian (only the nightly telemetry can show them):")
    for label in ATTACKS:
        if label == "passive_recording":
            continue
        print(f"  {label:20}" + "".join(
            f"{(str(results[n][label]['away_from_guardian']) + '%') if results[n][label]['away_from_guardian'] is not None else '-':>30}"
            for n in names))

    print("\nSTEP 4 - does it fit on a small chip?\n")
    for n in names:
        print(f"  {n:30} model size ~{detectors[n]:>8,} bytes   time per day ~{timings[n]:>7.1f} microseconds (laptop)")

    print("\nSTEP 5 - example decisions\n")
    for n in names:
        print(f"  {n}")
        for key, text in examples[n].items():
            print(f"    {key:28} {text}")
        print()

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"results": results, "model_size_bytes": detectors, "microseconds_per_day": timings,
                       "examples": examples}, f, indent=2)
        print(f"Saved results to {args.json}")


if __name__ == "__main__":
    main()
