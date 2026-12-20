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
    python scripts/run_detection.py
    python scripts/run_detection.py --json detection.json
"""
import argparse
import json

from latticeheart.attacks.active_attacks import ATTACKS
from latticeheart.detection.dataset import build_dataset
from latticeheart.detection.detectors import BASELINE_DAYS, compare_detectors

LABELS = ["normal", *ATTACKS]


def first_examples(decisions: list) -> dict:
    """Picks the first alert for each label, and the first miss for each attack, to show as examples."""
    examples = {}
    for row, (alert, reason) in decisions:
        label = row["label"]
        if alert and label not in examples:
            examples[label] = f"patient {row['patient']} day {row['day']}: {reason}"
        missed = f"missed {label}"
        if not alert and label not in ("normal", "passive_recording") and missed not in examples:
            examples[missed] = (f"patient {row['patient']} day {row['day']} "
                                f"(near Guardian: {bool(row['guardian_in_range'])}): {reason}")
    return examples


def main() -> None:
    """Reads the options, compares the three detectors and prints every step."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--patients", type=int, default=50)
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--closed-pairing", action="store_true")
    parser.add_argument("--json", metavar="FILE")
    args = parser.parse_args()

    rows = build_dataset(args.patients, args.days, seed=args.seed, pairing_open=not args.closed_pairing)
    comparison = compare_detectors(rows, LABELS)
    half = comparison["train_patients"]
    print(f"STEP 1 - dataset: {len(rows)} days ({args.patients} synthetic patients x {args.days} days)")
    print(f"STEP 2 - split: patients 1-{half} train the global model; patients {half + 1}-{args.patients} are tested")
    print(f"         on days {BASELINE_DAYS + 1}-{args.days} ({comparison['test_rows']} days). Days 1-{BASELINE_DAYS} are "
          f"each test patient's baseline.\n")

    results, timings, detectors = comparison["results"], comparison["microseconds_per_day"], comparison["model_size_bytes"]
    examples = {name: first_examples(decisions) for name, decisions in comparison["decisions"].items()}

    print("STEP 3 - share of days with an alert (higher is better for attacks, lower for normal days)\n")
    names = list(results)
    print(f"  {'':20}" + "".join(f"{n:>30}" for n in names))
    for label in LABELS:
        cells = []
        for n in names:
            e = results[n].get(label)
            cells.append(f"{e['percent']:>29}%" if e else f"{'-':>30}")
        print(f"  {label:20}" + "".join(cells))
    print(f"  {'false alarms/year':20}" + "".join(
        f"{results[n].get('normal', {}).get('false_alarms_per_patient_year', '-'):>30}" for n in names))

    print("\n  Attacks that happened AWAY from the Guardian (only the nightly telemetry can show them):")
    for label in ATTACKS:
        if label == "passive_recording":
            continue
        cells = []
        for n in names:
            away = results[n].get(label, {}).get("away_from_guardian")
            cells.append(f"{away:>29}%" if away is not None else f"{'-':>30}")
        print(f"  {label:20}" + "".join(cells))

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
