"""
generate_dataset.py
===================
Creates the labeled Phase 4 dataset (synthetic) as a CSV file and prints a
summary of what is inside.

Usage:
    python scripts/generate_dataset.py                          # 50 patients x 365 days
    python scripts/generate_dataset.py --patients 10 --days 90 --out small.csv
    python scripts/generate_dataset.py --closed-pairing          # implant only pairs at the clinic
"""
import argparse
import os
import statistics
from collections import Counter

from latticeheart.detection.dataset import build_dataset, write_csv

SUMMARY_COLUMNS = [
    ("radio_connect_requests", "connects"),
    ("radio_pairing_requests", "pairings"),
    ("radio_commands", "commands"),
    ("radio_failed_encryptions", "failed enc"),
    ("battery_drop", "batt drop %"),
    ("lower_rate_changed", "rate chg"),
    ("pacing_percent", "pacing %"),
    ("guardian_in_range", "in range"),
]


def main() -> None:
    """Reads the options, builds the dataset, saves the CSV and prints a summary per label."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--patients", type=int, default=50)
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--attack-rate", type=float, default=0.05, help="chance of an attack per day")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default="data/dataset.csv")
    parser.add_argument("--closed-pairing", action="store_true",
                        help="assume the implant only pairs in clinic mode (default: open to anyone)")
    args = parser.parse_args()

    rows = build_dataset(args.patients, args.days, args.attack_rate, args.seed, pairing_open=not args.closed_pairing)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    write_csv(rows, args.out)

    counts = Counter(r["label"] for r in rows)
    print(f"Wrote {len(rows)} rows ({args.patients} patients x {args.days} days) to {args.out}\n")
    print("Average of each column per label (what the Guardian saw that day):\n")
    header = f"  {'label':18} {'days':>6} " + " ".join(f"{name:>11}" for _, name in SUMMARY_COLUMNS)
    print(header)
    for label in ["normal", "passive_recording", "fake_pairing", "battery_drain", "malicious_command", "replay", "stealthy_drain"]:
        subset = [r for r in rows if r["label"] == label]
        if not subset:
            continue
        values = " ".join(f"{statistics.mean(r[col] for r in subset):>11.2f}" for col, _ in SUMMARY_COLUMNS)
        print(f"  {label:18} {counts[label]:>6} {values}")
    print("\n  passive_recording looks exactly like a normal day: a silent recorder leaves no trace.")


if __name__ == "__main__":
    main()
