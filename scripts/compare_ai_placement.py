"""
compare_ai_placement.py
=======================
Where should the AI run: on the Guardian, on the phone, or in the cloud?

  1. builds the dataset and runs the per-patient AI (same as run_detection.py)
  2. groups the attack days into attacks and keeps the ones the AI caught
  3. replays those alerts as if the AI ran on the Guardian, the phone or the
     cloud, with random nights where the phone is away or offline
  4. prints how late the alert (and the automatic shield) comes in each place,
     where the health data ends up, and what works without internet
  5. estimates whether the AI fits on two common Bluetooth chips

Usage:
    python scripts/compare_ai_placement.py
    python scripts/compare_ai_placement.py --phone-near 0.6 --internet 0.8
    python scripts/compare_ai_placement.py --json placement.json
"""
import argparse
import json

from latticeheart.attacks.active_attacks import ATTACKS
from latticeheart.detection.dataset import build_dataset
from latticeheart.detection.detectors import BASELINE_DAYS, PatientBaseline, compare_detectors
from latticeheart.detection.placement import LinkAssumptions, attack_episodes, chip_budget, compare_placements

LABELS = ["normal", *ATTACKS]
PLACE_NAMES = {"guardian": "On the Guardian", "phone": "On the phone", "cloud": "In the cloud"}


def yes_no(value: bool) -> str:
    """Prints a flag as yes or no."""
    return "yes" if value else "no"


def main() -> None:
    """Reads the options, runs the comparison and prints every step."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--patients", type=int, default=50)
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--phone-near", type=float, default=LinkAssumptions.phone_near_chance)
    parser.add_argument("--internet", type=float, default=LinkAssumptions.internet_chance)
    parser.add_argument("--outage", type=float, default=LinkAssumptions.outage_chance)
    parser.add_argument("--json", metavar="FILE")
    args = parser.parse_args()

    rows = build_dataset(args.patients, args.days, seed=args.seed)
    comparison = compare_detectors(rows, LABELS)
    decisions = comparison["decisions"][PatientBaseline.name]
    print(f"STEP 1 - dataset: {len(rows)} days; the per-patient AI checked {len(decisions)} test days")

    episodes = attack_episodes(decisions)
    caught = [e for e in episodes if e["first_alert_day"] is not None]
    print(f"STEP 2 - {len(episodes)} active attacks in the test days; the AI caught {len(caught)} of them")
    for e in caught[:3]:
        print(f"         example: patient {e['patient']}, {e['label']}, days {e['first_day']}-{e['last_day']}, "
              f"AI alerted on day {e['first_alert_day']}")

    links = LinkAssumptions(phone_near_chance=args.phone_near, internet_chance=args.internet,
                            outage_chance=args.outage)
    placement = compare_placements(decisions, args.days, links, seed=args.seed)
    print(f"\nSTEP 3 - link guesses: phone near the Guardian {links.phone_near_chance:.0%} of nights, "
          f"internet {links.internet_chance:.0%},")
    print(f"         {links.outage_chance:.0%} chance per night of a {links.outage_days[0]}-{links.outage_days[1]} "
          f"day outage (trip, lost phone)\n")

    print("STEP 4 - the same alerts, depending on where the AI runs\n")
    places = placement["places"]
    print(f"  {'':42}" + "".join(f"{PLACE_NAMES[p]:>18}" for p in places))
    lines = [
        ("alert + shield the same night", lambda v: f"{v['same_night_percent']}%"),
        ("average delay (nights)", lambda v: f"{v['average_delay_nights']}"),
        ("worst delay (nights)", lambda v: f"{v['worst_delay_nights']}"),
        ("alert only after the attack ended", lambda v: f"{v['alert_after_attack_ended_percent']}%"),
        ("alert never arrived", lambda v: f"{v['alert_never_arrived']}"),
        ("health data leaving Guardian (B/year)", lambda v: f"{v['health_bytes_leaving_guardian_per_year']}"),
        ("health data unsealed outside Guardian", lambda v: yes_no(v["health_data_unsealed_outside_guardian"])),
        ("works without internet", lambda v: yes_no(v["works_without_internet"])),
        ("sees the radio live (seconds)", lambda v: yes_no(v["sees_radio_live"])),
    ]
    for label, cell in lines:
        print(f"  {label:42}" + "".join(f"{cell(v):>18}" for v in places.values()))

    budget = chip_budget(BASELINE_DAYS, comparison["model_size_bytes"].get("Global Isolation Forest (AI)"))
    print("\nSTEP 5 - does the per-patient AI fit on a small chip? (estimate from counting operations)\n")
    print(f"  model {budget['model_bytes']} B + learning days {budget['learning_buffer_bytes']} B + "
          f"re-learning days {budget['relearn_buffer_bytes']} B = {budget['peak_ram_bytes']} B of memory at most")
    print(f"  daily check: {budget['daily_operations']} operations; learning once: about "
          f"{budget['learning_cycles']:,} chip cycles\n")
    for name, chip in budget["chips"].items():
        line = (f"  {name:38} AI uses {chip['ai_share_of_ram_percent']}% of {chip['ram_bytes'] // 1024} KB memory, "
                f"daily check {chip['daily_check_microseconds']} us, learning {chip['learning_milliseconds']} ms")
        print(line)
        if "global_forest_share_of_ram_percent" in chip:
            print(f"  {'':38} (the big global model would need {chip['global_forest_share_of_ram_percent']}% "
                  f"of that memory)")

    if args.json:
        with open(args.json, "w") as f:
            json.dump({"episodes": len(episodes), "caught": len(caught), "placement": placement,
                       "chip_budget": budget}, f, indent=2)
        print(f"\nJSON saved to {args.json}")


if __name__ == "__main__":
    main()
