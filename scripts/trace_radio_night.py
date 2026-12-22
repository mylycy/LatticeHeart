"""
trace_radio_night.py
====================
Follows one patient with the PHYSICAL shield (devices/radio.py), packet by
packet: for every packet the implant sends, how strong it arrives at the
spy, how strong the Guardian's jamming arrives, the resulting SINR, and
whether the spy could record it. Then the quantum attacker tries.

  1. The assumptions (powers, distances, the spy's receiver)
  2. Average signal levels at the spy, without fading
  3. Clinic pairing + nights, packet by packet
  4. Years later: the quantum attacker on what was recorded

Usage:
    python scripts/trace_radio_night.py                       # ordinary receiver, spy at 3 m
    python scripts/trace_radio_night.py --cancel 25           # MIMO spy that cancels 25 dB of jamming
    python scripts/trace_radio_night.py --distance 10 --jam 10
    python scripts/trace_radio_night.py --body-loss 10        # implant close to the skin
    python scripts/trace_radio_night.py --json radio.json     # also save as JSON
"""
import argparse
import json
import random
from dataclasses import asdict

from latticeheart.attacks.quantum_attacker import QuantumAttacker
from latticeheart.core import crypto
from latticeheart.core.protocol import QuantumOracle
from latticeheart.devices import Air, Guardian, Implant
from latticeheart.devices.radio import RadioSetup, RadioShield, guardian_self_cancel_needed_db, mean_levels


def run(setup: RadioSetup, days: int, seed: int, radio_seed: int) -> dict:
    """Pairs the Guardian with one implant under the physical shield, runs the nights, attacks."""
    oracle, air, implant = QuantumOracle(), Air(), Implant(seed=seed)
    shield = RadioShield(implant.name, setup, random.Random(radio_seed))
    hospital_key, _ = crypto.ml_kem_768_keygen()
    guardian = Guardian(hospital_key, shield)
    guardian.pair_with_implant(air, implant, oracle)
    for day in range(1, days + 1):
        guardian.nightly_exchange(air, implant, day, seal=False)
    report = QuantumAttacker(oracle).attack_radio(air.recorded, guardian.name, implant.name)
    return {"decisions": shield.decisions, "ltk_recovered": report.ltk_recovered,
            "nights_read": report.nights_read, "days": days}


def main() -> None:
    """Parses the options, runs one patient and prints every step."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--distance", type=float, default=3.0, help="spy distance from the implant in m (default 3)")
    parser.add_argument("--jam", type=float, default=0.0, help="Guardian jam power in dBm (default 0)")
    parser.add_argument("--cancel", type=float, default=0.0,
                        help="dB of jamming the spy can cancel (0 = ordinary, 25 = MIMO; default 0)")
    parser.add_argument("--body-loss", type=float, default=25.0, help="body loss in dB (default 25)")
    parser.add_argument("--days", type=int, default=3, help="number of nights (default 3)")
    parser.add_argument("--seed", type=int, default=7, help="simulated patient (default 7)")
    parser.add_argument("--radio-seed", type=int, default=1, help="randomness of the fading (default 1)")
    parser.add_argument("--json", metavar="FILE", help="also save the trace as JSON")
    args = parser.parse_args()

    setup = RadioSetup(spy_distance_m=args.distance, jam_dbm=args.jam, spy_cancellation_db=args.cancel,
                       body_loss_db=args.body_loss, spy_antenna_gain_db=10.0)
    levels = mean_levels(setup)
    result = run(setup, args.days, args.seed, args.radio_seed)

    print("=" * 72)
    print("STEP 1 - Assumptions (all of them guesses, see devices/radio.py)")
    print("=" * 72)
    print(f"  implant power {setup.implant_tx_dbm:g} dBm, body loss {setup.body_loss_db:g} dB")
    print(f"  Guardian worn {setup.guardian_offset_m:g} m from the implant, jamming at {setup.jam_dbm:g} dBm")
    print(f"  spy {setup.spy_distance_m:g} m away on the far side, {setup.spy_antenna_gain_db:g} dB antenna, "
          f"cancels {setup.spy_cancellation_db:g} dB of jamming, needs SINR >= {setup.spy_required_sinr_db:g} dB")

    print("\n" + "=" * 72)
    print("STEP 2 - Average levels at the spy (before fading)")
    print("=" * 72)
    print(f"  implant's packet arrives at   {levels['implant_at_spy_dbm']:>6} dBm")
    print(f"  Guardian's jamming arrives at {levels['jam_at_spy_dbm']:>6} dBm")
    print(f"  SNR with the shield OFF:      {levels['snr_without_shield_db']:>6} dB  (the spy hears everything)")
    print(f"  SINR with the shield ON:      {levels['sinr_with_shield_db']:>6} dB  (needs {setup.spy_required_sinr_db:g})")
    print(f"  The Guardian must cancel {guardian_self_cancel_needed_db(setup)} dB of its own noise "
          f"to still hear the implant.")

    print("\n" + "=" * 72)
    print("STEP 3 - Every packet the implant sent, as the spy saw it")
    print("=" * 72)
    for d in result["decisions"]:
        where = "pairing" if d["session"] == 0 else f"night {d['session']}"
        fate = "RECORDED by spy" if d["recorded"] else "lost (jammed)"
        print(f"  [{where:7}] {d['packet']:18} SINR {d['sinr_db']:>6} dB -> {fate}")
    got = sum(d["recorded"] for d in result["decisions"])
    print(f"  Spy recorded {got} of {len(result['decisions'])} implant packets.")

    print("\n" + "=" * 72)
    print("STEP 4 - Years later: the quantum attacker")
    print("=" * 72)
    if result["ltk_recovered"]:
        print(f"  Rebuilt the key from the pairing. Nights read: {result['nights_read']} of {result['days']}.")
    else:
        print("  Could NOT rebuild the key: it missed the implant's public key or Pairing Random.")
        print(f"  Nights read: 0 of {result['days']}.")

    if args.json:
        data = {"setup": asdict(setup), "mean_levels": levels,
                "guardian_self_cancel_needed_db": guardian_self_cancel_needed_db(setup), **result}
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"\nSaved trace to {args.json}")


if __name__ == "__main__":
    main()
