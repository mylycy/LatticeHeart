"""
trace_hopping.py
================
One BLE connection, event by event: which channel it jumps to, and what
each kind of spy records.

  1. the Guardian opens a connection: CONNECT_IND with the hop parameters,
     sent in the clear on an advertising channel
  2. the channel of each connection event (CSA #2 by default)
  3. the same connection seen by each spy, packet by packet
  4. optionally the shield: the Guardian jams only the current channel

Usage:
    python scripts/trace_hopping.py                       # a nightly read, all four spies
    python scripts/trace_hopping.py --pairing             # the clinic pairing instead
    python scripts/trace_hopping.py --spy one_dongle --seed 3
    python scripts/trace_hopping.py --shield --cancel 25  # shield on, MIMO spy
    python scripts/trace_hopping.py --json hopping.json
"""
import argparse
import json
import random

from latticeheart.devices.hopping import (
    SPY_MODELS, Connection, jam_power_saving_db, night_packets, pairing_packets, schedule, spy_on_connection,
)
from latticeheart.devices.radio import RadioSetup, RadioShield
from latticeheart.experiments.report import HOPPING_SPY_LABELS


def main() -> None:
    """Reads the options, runs one connection past the chosen spies and prints every step."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--spy", choices=SPY_MODELS, action="append", help="repeat to pick several (default: all)")
    parser.add_argument("--pairing", action="store_true", help="trace the clinic pairing instead of a nightly read")
    parser.add_argument("--channels", type=int, default=37, help="channels in use (fewer when Wi-Fi blocks some)")
    parser.add_argument("--csa", type=int, choices=(1, 2), default=2)
    parser.add_argument("--shield", action="store_true", help="the Guardian jams the current channel")
    parser.add_argument("--jam", type=float, default=0.0, help="jam power in dBm")
    parser.add_argument("--cancel", type=float, default=0.0, help="dB of jamming the spy's MIMO receiver cancels")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", metavar="FILE")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    conn = Connection.random(rng, args.channels, args.csa)
    packets = pairing_packets() if args.pairing else night_packets()
    timeline = schedule(packets)
    events = timeline[-1][0] + 1
    channels = conn.channels(events)

    print("STEP 1 - the Guardian opens the connection (CONNECT_IND, in the clear, on advertising channel "
          f"{rng.choice((37, 38, 39))})")
    print(f"         Access Address 0x{conn.access_address:08X}, hop increment {conn.hop}, "
          f"interval {conn.interval_ms:g} ms, {len(conn.used)} channels in use, CSA #{conn.csa}")
    print("         Anyone who hears this packet can compute every next channel.\n")

    print(f"STEP 2 - channel of each connection event ({'clinic pairing' if args.pairing else 'nightly read'})")
    print("         " + " ".join(f"{c:>2}" for c in channels) + "\n")

    print("STEP 3 - what each spy records (* = the recorder needs this packet, D = health data)\n")
    out = {"connection": {"access_address": conn.access_address, "hop": conn.hop, "used": conn.used,
                          "csa": conn.csa, "interval_ms": conn.interval_ms},
           "channels": channels, "spies": {}}
    setup = RadioSetup(spy_antenna_gain_db=10.0, jam_dbm=args.jam, spy_cancellation_db=args.cancel)
    for model in args.spy or SPY_MODELS:
        shield = None
        if args.shield:
            shield = RadioShield("Implant", setup, random.Random(args.seed))
            shield.on()
        result = spy_on_connection(conn, packets, model, random.Random(args.seed + 1), shield)
        start = "caught CONNECT_IND" if result.caught_connect_ind else "missed CONNECT_IND"
        follow = ("follows from event 0" if result.following_from_event == 0 else
                  f"starts following at event {result.following_from_event}" if result.following_from_event
                  else "the connection ended before it could work out the jumps")
        print(f"  {HOPPING_SPY_LABELS[model]}: {start if model in ('one_dongle', 'three_dongles') else 'no CONNECT_IND needed'}"
              f", {follow if model != 'parked' else 'stays on one channel'}")
        for entry, (_, packet) in zip(result.log, timeline):
            mark = "*" if packet.needed else ("D" if packet.data else " ")
            print(f"    event {entry['event']:>2} ch {entry['channel']:>2} | spy on {str(entry['spy_channel']):>3} | "
                  f"{mark} {entry['sender']:<8} {entry['packet']:<18} -> {entry['status']}")
        verdict = "GOT EVERYTHING IT NEEDS" if result.success else "not enough"
        print(f"    => {verdict} (needed packets missed: {len(result.missed)}, jammed: {len(result.jammed)}, "
              f"health data packets recorded: {result.data_recorded}/{result.data_packets})\n")
        out["spies"][model] = {"caught_connect_ind": result.caught_connect_ind,
                               "following_from_event": result.following_from_event, "success": result.success,
                               "missed": result.missed, "jammed": result.jammed, "log": result.log}

    print(f"STEP 4 - the shield {'is on' if args.shield else 'is off (try --shield)'}")
    print(f"         The Guardian chose the hop parameters, so it only jams the current 2 MHz channel: "
          f"{jam_power_saving_db(len(conn.used))} dB less total power than jamming all {len(conn.used)} channels.")

    if args.json:
        with open(args.json, "w") as f:
            json.dump(out, f, indent=2)
        print(f"\nJSON saved to {args.json}")


if __name__ == "__main__":
    main()
