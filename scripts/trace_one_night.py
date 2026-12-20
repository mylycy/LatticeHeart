"""
trace_one_night.py
==================
Follows ONE night of telemetry, step by step, from the implant's sensors
to the radio and then to a future quantum attacker:

  1. telemetry.py creates the day's reading
  2. the reading is packed into bytes
  3. protocol.py pairs the devices and sends the bytes encrypted
  4. the Transcript shows what a radio recorder captured
  5. the attacker rebuilds the key and decrypts the recording

Usage:
    python scripts/trace_one_night.py                # readable step-by-step output
    python scripts/trace_one_night.py --json out.json  # also save everything as JSON
"""
import argparse
import json

from latticeheart.core.protocol import (
    QuantumOracle,
    Transcript,
    decrypt_session,
    attacker_recover_ltk,
    encrypted_session,
    pair_with_ecdh,
)
from latticeheart.core.telemetry import DailyTelemetry, TelemetryGenerator

CENTRAL, PERIPHERAL = "Reader/App", "Implant"


def hex_preview(data: bytes, limit: int = 24) -> str:
    """Shows the first bytes of a packet in hexadecimal, followed by '...' if it is longer."""
    text = data.hex(" ")
    return text if len(data) <= limit else data[:limit].hex(" ") + " ..."


def trace(seed: int, day: int) -> dict:
    # Step 1: the implant measures the day.
    """Runs one night from start to finish and returns every step as a dictionary."""
    generator = TelemetryGenerator(seed)
    for earlier in range(1, day):  # advance the patient to the chosen day
        generator.day(earlier)
    reading = generator.day(day)

    # Step 2: pack it into bytes, the form that goes inside the radio packet.
    plaintext = reading.to_bytes()

    # Step 3: pairing (once) and the nightly encrypted connection.
    oracle, transcript = QuantumOracle(), Transcript()
    ltk = pair_with_ecdh(transcript, CENTRAL, PERIPHERAL, oracle)
    encrypted_session(transcript, 1, CENTRAL, PERIPHERAL, ltk, plaintext)

    # Step 5: years later, the attacker uses only the recording.
    recovered_ltk = attacker_recover_ltk(transcript, oracle, CENTRAL, PERIPHERAL)
    decrypted = decrypt_session(transcript, 1, recovered_ltk, CENTRAL, PERIPHERAL)
    stolen = DailyTelemetry.from_bytes(decrypted)

    return {
        "step1_reading": reading.to_dict(),
        "step2_plaintext_hex": plaintext.hex(),
        "step2_plaintext_bytes": len(plaintext),
        "step4_recording": [
            {
                "session": p.session, "phase": p.phase, "name": p.name, "sender": p.sender,
                "bytes": p.size_bytes, "in_the_clear": p.in_the_clear, "payload_hex": p.payload.hex(),
            }
            for p in transcript.pdus
        ],
        "step5_attack": {
            "ltk_recovered": recovered_ltk == ltk,
            "decrypted_reading": stolen.to_dict(),
            "matches_original": stolen == reading,
        },
    }


def print_trace(result: dict) -> None:
    """Prints the steps returned by trace() in a readable way."""
    r = result["step1_reading"]
    print("STEP 1 - telemetry.py: what the implant measured today")
    print(f"  day {r['day']} | battery {r['battery_percent']}% | heart rate avg {r['heart_rate_avg_bpm']} "
          f"(min {r['heart_rate_min_bpm']}, max {r['heart_rate_max_bpm']}) bpm | pacing {r['pacing_percent']}% "
          f"| lead impedance {r['lead_impedance_ohms']} ohms")
    for e in r["episodes"] or [None]:
        print("  episodes: none" if e is None else
              f"  episode: {e['type']} for {e['duration_seconds']} s, peak {e['max_heart_rate_bpm']} bpm")

    print(f"\nSTEP 2 - to_bytes(): the same reading packed into {result['step2_plaintext_bytes']} bytes")
    print(f"  {bytes.fromhex(result['step2_plaintext_hex']).hex(' ')}")

    print("\nSTEP 3 + 4 - protocol.py: what went over the air (what a recorder captures)")
    for p in result["step4_recording"]:
        state = "clear    " if p["in_the_clear"] else "ENCRYPTED"
        where = "pairing" if p["session"] == 0 else f"night {p['session']}"
        print(f"  [{where:7}] {p['name']:18} {p['sender']:10} {p['bytes']:>3} B {state}  "
              f"{hex_preview(bytes.fromhex(p['payload_hex']))}")
    print("  -> the telemetry is inside the last 'Data' packet: unreadable without the key.")

    a = result["step5_attack"]
    s = a["decrypted_reading"]
    print("\nSTEP 5 - years later: attacker + quantum computer, using only the recording")
    print(f"  rebuilt the key (LTK): {a['ltk_recovered']}")
    print(f"  decrypted: battery {s['battery_percent']}%, heart rate avg {s['heart_rate_avg_bpm']} bpm, "
          f"episodes {[e['type'] for e in s['episodes']] or 'none'}")
    print(f"  identical to what the implant sent: {a['matches_original']}")


def main() -> None:
    """Reads the options, runs the trace, prints it and optionally saves it as JSON."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=7, help="which simulated patient (default 7)")
    parser.add_argument("--day", type=int, default=4, help="which day since implant (default 4)")
    parser.add_argument("--json", metavar="FILE", help="also save the full trace as JSON")
    args = parser.parse_args()

    result = trace(args.seed, args.day)
    print_trace(result)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        print(f"\nSaved full trace to {args.json}")


if __name__ == "__main__":
    main()
