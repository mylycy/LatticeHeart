"""
test_real_heart.py
==================
Tests the detectors with real heart rates from public wearable data.

  1. reads raw heart-rate samples (or a daily summary made earlier) and
     turns them into one row per person per day
  2. heart rate only: learns each person's normal from their first days and
     counts false alarms on the later days (no attacks added)
  3. full test: the simulated patients of Phase 5, with their heart rate
     swapped for real people's; the three detectors run with invented and
     with real heart rates, side by side
  4. how much the heart rate varies from day to day, invented vs real

Data (free, public; download it yourself, it is not in the repository):
  - PMData: https://datasets.simula.no/pmdata/ (CC BY 4.0). Unzip and pass
    the folder with --pmdata.
  - Fitabase Fitbit data, 2016 (CC0): pass the heartrate_seconds_merged.csv
    files with --fitbit.
  - Or a daily summary saved earlier with --save-daily: --daily FILE.

Usage:
    python scripts/test_real_heart.py --daily examples/real_heart_daily_pmdata.csv --baseline 60
    python scripts/test_real_heart.py --pmdata ~/pmdata --save-daily daily.csv --json real_heart.json
    python scripts/test_real_heart.py --fitbit a.csv b.csv --baseline 14
"""
import argparse
import json

from latticeheart.detection.detectors import PatientBaseline, RuleDetector
from latticeheart.detection.real_heart import (
    LABELS, daily_heart_rate, fitbit_samples, heart_only_check, load_daily, pmdata_samples, real_heart_experiment,
    save_daily,
)


def main() -> None:
    """Reads the options, runs both tests and prints every step."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pmdata", metavar="FOLDER")
    source.add_argument("--fitbit", metavar="CSV", nargs="+")
    source.add_argument("--daily", metavar="CSV")
    parser.add_argument("--baseline", type=int, default=60, help="days each person's normal is learned from")
    parser.add_argument("--min-test-days", type=int, default=14)
    parser.add_argument("--min-minutes", type=int, default=600, help="minutes of data needed for a day to count")
    parser.add_argument("--save-daily", metavar="CSV")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", metavar="FILE")
    args = parser.parse_args()

    if args.daily:
        people = load_daily(args.daily)
        origin = f"daily summary {args.daily}"
    else:
        samples = pmdata_samples(args.pmdata) if args.pmdata else fitbit_samples(args.fitbit)
        people = daily_heart_rate(samples, args.min_minutes)
        origin = "raw samples -> 1-minute averages -> days"
    if args.save_daily:
        save_daily(people, args.save_daily)

    total_days = sum(len(d) for d in people.values())
    print(f"STEP 1 - {origin}: {len(people)} people, {total_days} good days "
          f"(at least {args.min_minutes} minutes of data)")
    first = max(people, key=lambda p: len(people[p]))
    print(f"         example, person {first} ({len(people[first])} days):")
    for d in people[first][:5]:
        print(f"           {d['date']}  average {d['avg']:>3} bpm  minimum {d['min']:>3}  maximum {d['max']:>3}  "
              f"({d['minutes']} minutes)")

    check = heart_only_check(people, args.baseline)
    print(f"\nSTEP 2 - heart rate only: learn from each person's first {args.baseline} days, test the rest "
          f"(pacemaker floor {check['lower_rate']} bpm)")
    print(f"    {'person':>12} | {'test days':>9} | {'usual avg':>9} | {'spread':>6} | {'usual min':>9} | "
          f"{'spread':>6} | {'worst day':>9} | alarms at 4 / 5 / 6 spreads")
    for row in check["people"]:
        a = row["alarms"]
        print(f"    {row['person']:>12} | {row['test_days']:>9} | {row['usual_avg']:>9g} | {row['spread_avg']:>6} | "
              f"{row['usual_min']:>9g} | {row['spread_min']:>6} | {row['worst_score']:>8}x | "
              f"{a[4.0]} / {a[5.0]} / {a[6.0]}")
    fa = check["false_alarms_per_person_year"]
    print(f"    false alarms per person-year over {check['test_days']} test days: "
          f"{fa[4.0]} at 4 spreads, {fa[5.0]} at 5, {fa[6.0]} at 6 (the AI uses 6)")

    result = real_heart_experiment(people, args.baseline, args.min_test_days, seed=args.seed)
    print(f"\nSTEP 3 - full test: {result['patients']} simulated patients, {result['days_per_patient']} days each, "
          f"heart rate from {result['people']} real people")
    names = [RuleDetector.name, PatientBaseline.name]
    short = {RuleDetector.name: "rules", PatientBaseline.name: "AI"}
    print(f"    {'':20}" + "".join(f"{short[n] + ', ' + run.split()[0]:>18}" for run in result["runs"] for n in names))
    for label in LABELS:
        cells = []
        for run in result["runs"].values():
            for n in names:
                e = run["results"][n].get(label)
                cells.append(f"{e['percent']:>17}%" if e else f"{'-':>18}")
        print(f"    {label:20}" + "".join(cells))
    cells = [f"{run['results'][n].get('normal', {}).get('false_alarms_per_patient_year', '-'):>18}"
             for run in result["runs"].values() for n in names]
    print(f"    {'false alarms/year':20}" + "".join(cells))
    for label, run in result["runs"].items():
        print(f"    AI false alarms by column ({label}): {run['ai_false_alarm_columns'] or 'none'}")

    spread = result["mean_spread_bpm"]
    print("\nSTEP 4 - how much the heart rate changes from day to day (average spread per patient, normal days)")
    for col in ("heart_rate_avg_bpm", "heart_rate_min_bpm"):
        print(f"    {col:20} invented {spread['invented'][col]:>5} bpm   real {spread['real'][col]:>5} bpm   "
              f"real before the pacemaker floor {spread['real_before_floor'][col]:>5} bpm")

    if args.json:
        with open(args.json, "w") as f:
            json.dump({"people": len(people), "good_days": total_days, "heart_only": check, "full": result},
                      f, indent=2, default=str)
        print(f"\nJSON saved to {args.json}")


if __name__ == "__main__":
    main()
