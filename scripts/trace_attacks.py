"""
trace_attacks.py
================
Runs each Phase 4 attack once on the same simulated patient, step by step:
what the attacker sent, what the implant did, what the Guardian's radio
saw, and what changed in that night's telemetry.

Usage:
    python scripts/trace_attacks.py
    python scripts/trace_attacks.py --json attacks.json
"""
import argparse
import json
import random
from collections import Counter

from latticeheart.attacks.active_attacks import ATTACKS, CLINIC, Day, clinic_setup
from latticeheart.devices import Air, Guardian, Implant, Shield
from latticeheart.detection.monitor import radio_features

EXPLAIN = {
    "passive_recording": "a silent antenna records the air; it sends nothing",
    "fake_pairing": "an unknown device pairs with the implant using 'Just Works'",
    "battery_drain": "an unknown device opens thousands of connections",
    "malicious_command": "fake pairing, then an unscheduled change of the lower rate",
    "replay": "an old clinic command is re-sent, pretending to be the clinic",
    "stealthy_drain": "a few connections a day, staying under a known alarm threshold",
}


def reading_line(r) -> str:
    """Formats one night of telemetry as a short line of text."""
    return (f"battery {r.battery_percent}% | heart rate {r.heart_rate_avg_bpm} bpm "
            f"(min {r.heart_rate_min_bpm}) | pacing {r.pacing_percent}% | lower rate {r.lower_rate_bpm} bpm")


def main() -> None:
    """Sets up one patient, runs each attack once and prints what happened."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=4)
    parser.add_argument("--json", metavar="FILE")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    implant = Implant(seed=args.seed)
    guardian = Guardian(b"\x00" * 1184, Shield(implant.name, 0.9, random.Random(0)))
    world = Day(implant=implant, air=Air(), rng=rng)
    clinic_setup(world)
    guardian.pair_with_implant(Air(), implant)

    guardian.nightly_exchange(Air(), implant, 1, seal=False)
    baseline = guardian.last_reading
    print("SETUP - clinic paired and programmed the implant; the Guardian paired with the shield on")
    print(f"  night 1 (normal): {reading_line(baseline)}\n")

    results = []
    for number, (name, attack) in enumerate(ATTACKS.items(), start=2):
        rate_before = implant.lower_rate_bpm
        world.air = Air()
        outcome = attack(world)
        sent = Counter(p.name for p in world.air.delivered.pdus if p.sender != implant.name)
        answers = Counter(p.name for p in world.air.delivered.pdus if p.sender == implant.name)
        seen = radio_features(world.air.delivered.pdus, implant.name, guardian.name, CLINIC)
        guardian.nightly_exchange(Air(), implant, number, seal=False)
        night = guardian.last_reading

        print(f"ATTACK {number - 1} - {name}: {EXPLAIN[name]}")
        print(f"  attacker sent:   {dict(sent) or 'nothing'}")
        print(f"  implant replied: {dict(answers) or 'nothing'}")
        print(f"  outcome:         {outcome}")
        print(f"  Guardian radio:  { {k: v for k, v in seen.items() if v} or 'nothing unusual' }")
        print(f"  night {number}:        {reading_line(night)}\n")
        results.append({"attack": name, "sent": dict(sent), "implant_replied": dict(answers),
                        "outcome": outcome, "guardian_radio": seen, "night_telemetry": night.to_dict()})
        implant.lower_rate_bpm = rate_before  # the clinic undoes any change before the next attack

    print("Note: these attacks only exist inside the simulation. The implant's real permission rules")
    print("(who may pair, who may change settings) are unknown; here both are assumed open.")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"baseline": baseline.to_dict(), "attacks": results}, f, indent=2)
        print(f"\nSaved trace to {args.json}")


if __name__ == "__main__":
    main()
