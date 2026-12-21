"""
trace_guardian_night.py
=======================
Follows the whole Guardian flow with real device objects, step by step:

  1. Clinic: the Guardian pairs with the implant, shield ON
  2. Night: shield ON -> the implant sends its telemetry -> shield OFF
  3. The Guardian seals the reading with ML-KEM-768 for the hospital
  4. The phone carries the sealed packet; the hospital opens it
  5. Years later: the quantum attacker tries everything it recorded

Usage:
    python scripts/trace_guardian_night.py                       # shield 90% effective
    python scripts/trace_guardian_night.py --shield 0            # no shield, to compare
    python scripts/trace_guardian_night.py --spy fixed_position  # a spy in a fixed spot (see devices/air.py)
    python scripts/trace_guardian_night.py --json guardian.json  # also save as JSON
"""
import argparse
import json

from latticeheart.devices.air import SPY_MODELS
from latticeheart.experiments.scenarios import guardian_full_night


def describe(pdu, jammed_ids) -> str:
    """Formats one radio packet and says whether the spy recorded it or the shield jammed it."""
    state = "clear    " if pdu.in_the_clear else "ENCRYPTED"
    fate = "JAMMED (spy got nothing)" if id(pdu) in jammed_ids else "recorded by spy"
    where = "pairing" if pdu.session == 0 else f"night {pdu.session}"
    return f"  [{where:7}] {pdu.name:18} {pdu.sender:9} {pdu.size_bytes:>3} B {state} -> {fate}"


def summary(reading) -> str:
    """Formats one day of telemetry as a short line of text."""
    r = reading.to_dict()
    eps = ", ".join(f"{e['type']} {e['duration_seconds']}s peak {e['max_heart_rate_bpm']}bpm" for e in r["episodes"])
    return (f"day {r['day']}: battery {r['battery_percent']}%, heart rate {r['heart_rate_avg_bpm']} bpm "
            f"(min {r['heart_rate_min_bpm']}, max {r['heart_rate_max_bpm']}), pacing {r['pacing_percent']}%, "
            f"episodes: {eps or 'none'}")


def main() -> None:
    """Reads the options, runs the full Guardian flow and prints every step."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shield", type=float, default=0.9, help="shield effectiveness 0..1 (default 0.9)")
    parser.add_argument("--spy", choices=SPY_MODELS, default="independent",
                        help="how the spy's luck is spread (default independent)")
    parser.add_argument("--shield-seed", type=int, default=1, help="randomness of the shield/spy (default 1)")
    parser.add_argument("--days", type=int, default=3, help="number of nights (default 3)")
    parser.add_argument("--seed", type=int, default=7, help="simulated patient (default 7)")
    parser.add_argument("--json", metavar="FILE", help="also save the trace as JSON")
    args = parser.parse_args()

    result = guardian_full_night(seed=args.seed, days=args.days, shield_effectiveness=args.shield,
                                 shield_seed=args.shield_seed, spy=args.spy)
    air, attack = result["air"], result["attack"]
    jammed_ids = {id(p) for p in air.jammed}

    print(f"Shield effectiveness: {args.shield:.0%}  (an assumption, see README) | spy model: {args.spy}\n")
    print("STEP 1 - clinic: Guardian pairs with the implant, shield ON")
    for pdu in air.delivered.pdus:
        if pdu.session == 0:
            print(describe(pdu, jammed_ids))

    print("\nSTEP 2 - each night: shield ON -> implant sends telemetry -> shield OFF")
    for pdu in air.delivered.pdus:
        if pdu.session > 0:
            print(describe(pdu, jammed_ids))
    print("  The Guardian received every packet (it holds the LTK) and decrypted the telemetry.")

    print("\nSTEP 3 - the Guardian seals each reading with ML-KEM-768 (only the hospital can open it)")
    for night, size in enumerate(result["sealed_sizes"], start=1):
        print(f"  night {night}: sealed packet of {size} bytes (1088 ML-KEM + 12 nonce + data + 16 tag)")

    print("\nSTEP 4 - the phone only carries the packets; the hospital opens them")
    for reading in result["hospital_received"]:
        print(f"  {summary(reading)}")
    print(f"  identical to what the implant measured: {result['hospital_received'] == result['sent']}")

    print("\nSTEP 5 - years later: quantum attacker with everything it recorded")
    print(f"  radio: {len(air.jammed)} of {len(air.delivered.pdus)} packets were jammed")
    print(f"  radio: rebuilt the implant's LTK: {attack.ltk_recovered}")
    print(f"  radio: nights read: {attack.nights_read} of {attack.nights_recorded}")
    for reading in attack.readings:
        print(f"    stolen -> {summary(reading)}")
    print(f"  phone uploads (ML-KEM): opened {attack.sealed_packets_opened} of {attack.sealed_packets_recorded}")

    print("\nGuardian log: " + " | ".join(result["guardian_log"]))

    if args.json:
        data = {
            "shield_effectiveness": args.shield,
            "spy": args.spy,
            "air": [
                {"session": p.session, "name": p.name, "sender": p.sender, "bytes": p.size_bytes,
                 "in_the_clear": p.in_the_clear, "jammed": id(p) in jammed_ids, "payload_hex": p.payload.hex()}
                for p in air.delivered.pdus
            ],
            "sealed_packet_sizes": result["sealed_sizes"],
            "hospital_received": [r.to_dict() for r in result["hospital_received"]],
            "attack": {
                "ltk_recovered": attack.ltk_recovered,
                "nights_recorded": attack.nights_recorded,
                "nights_read": attack.nights_read,
                "stolen_readings": [r.to_dict() for r in attack.readings],
                "sealed_packets_recorded": attack.sealed_packets_recorded,
                "sealed_packets_opened": attack.sealed_packets_opened,
            },
            "guardian_log": result["guardian_log"],
        }
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"\nSaved trace to {args.json}")


if __name__ == "__main__":
    main()
