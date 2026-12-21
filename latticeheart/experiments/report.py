"""
report.py
=========
The printing layer. No crypto and no protocol logic here: it only formats
what scenarios.py returned.
"""
from latticeheart.core.protocol import Transcript

LINE = "=" * 72


def print_pairing(transcript: Transcript, title: str) -> None:
    """Prints every pairing packet plus a one-line summary of later sessions."""
    print(f"\n--- {title} ---")
    for pdu in transcript.pdus:
        if pdu.session == 0:
            state = "IN THE CLEAR" if pdu.in_the_clear else "ENCRYPTED"
            print(f"  [{pdu.phase:13}] {pdu.name:18} from {pdu.sender:10} {pdu.size_bytes:>5} bytes  ({state})")
    sessions = transcript.sessions
    if sessions:
        session_bytes = sum(p.size_bytes for p in transcript.pdus if p.session > 0)
        print(f"  + {len(sessions)} encrypted session(s) reusing the same LTK: {session_bytes} bytes")
    print(f"  Total: {transcript.total_bytes} bytes | in the clear: {transcript.bytes_in_the_clear} bytes "
          f"({transcript.bytes_in_the_clear / transcript.total_bytes:.0%})")


def print_attack(attack: dict) -> None:
    """Prints whether the future attacker rebuilt the key and, if so, what it read."""
    if not attack["ltk_recovered"]:
        print("  >> Future quantum attacker: could NOT rebuild the key. Data stays private.")
        return
    print("  >> Future quantum attacker: rebuilt the key and decrypted the recording.")
    first = attack["readings"][0].to_dict()
    episodes = ", ".join(e["type"] for e in first["episodes"]) or "none"
    print(f"     What they read: battery {first['battery_percent']}%, "
          f"heart rate {first['heart_rate_avg_bpm']} bpm (min {first['heart_rate_min_bpm']}, "
          f"max {first['heart_rate_max_bpm']}), pacing {first['pacing_percent']}%, episodes: {episodes}")


def print_scenario_a(result: dict) -> None:
    """Prints Scenario A: pairing packets and the attack result."""
    print(f"\n{LINE}\n{result['name'].upper()}: implant <-> reader, direct (ECDH)\n{LINE}")
    print_pairing(result["transcript"], "Implant <-> Reader/App")
    print_attack(result["attack"])


def print_scenario_b(result: dict) -> None:
    """Prints Scenario B: both legs (implant and hospital) and their attack results."""
    print(f"\n{LINE}\n{result['name'].upper()}\n{LINE}")
    print_pairing(result["inner_leg"]["transcript"], "Leg 1: Implant <-> Guardian (implant unchanged, ECDH)")
    print_attack(result["inner_leg"]["attack"])
    print_pairing(result["outer_leg"]["transcript"], "Leg 2: Guardian <-> Hospital (ML-KEM-768)")
    print_attack(result["outer_leg"]["attack"])


def print_scenario_c(result: dict) -> None:
    """Prints Scenario C: how much is exposed after 1, 5 and 10 years."""
    print(f"\n{LINE}\n{result['name'].upper()}\n{LINE}")
    print(f"  One pairing, then one telemetry read per night for {result['days']} nights, same LTK.")
    print(f"  Key rebuilt by the future attacker: {result['ltk_recovered']}\n")
    print(f"  {'After':>8} | {'nights exposed':>14} | {'arrhythmia episodes':>19} | {'bytes recorded':>14} | pairings to break")
    for row in result["rows"]:
        print(f"  {row['year']:>3} year{'s' if row['year'] > 1 else ' '} | {row['readings_exposed']:>14} | "
              f"{row['episodes_exposed']:>19} | {row['bytes_recorded']:>14} | {row['pairings_to_break']}")
    print("\n  Breaking ONE pairing opens EVERY night recorded under it.")


def print_scenario_d(result: dict) -> None:
    """Prints Scenario D: pairings broken and nights read for each shield level."""
    print(f"\n{LINE}\n{result['name'].upper()}\n{LINE}")
    print(f"  {result['trials']} simulated patients per row: clinic pairing + {result['nights']} nightly reads,")
    print("  shield on during every exchange the Guardian starts. 0% = no shield.\n")
    print(f"  {'shield effectiveness':>20} | {'pairings broken':>15} | {'nights read':>11}")
    for row in result["rows"]:
        print(f"  {row['shield_effectiveness']:>19.0%} | {row['pairings_broken_percent']:>14}% | {row['nights_read_percent']:>10}%")
    print("""
  "Effectiveness" = chance that one implant packet reaches the spy too damaged
  to record. It is an ASSUMPTION standing in for distance, antennas and power;
  a real shield's value is unknown and may be much lower (e.g. MIMO attackers).
  Each packet is jammed independently, which is OPTIMISTIC: a spy with a
  better position or antenna would tend to capture all packets, not a random
  half (Scenario E tests this). The shield only protects exchanges the Guardian starts.""")


SPY_LABELS = {
    "independent": "independent (each packet)",
    "per_exchange": "per exchange (each night)",
    "fixed_position": "fixed position (for good)",
}


def print_scenario_e(result: dict) -> None:
    """Prints Scenario E: the same shield against the three spy models."""
    print(f"\n{LINE}\n{result['name'].upper()}\n{LINE}")
    print(f"  {result['trials']} simulated patients per cell, {result['nights']} nights each.")
    print("  Every spy loses the same share of implant packets on average; only HOW the")
    print("  losses are grouped changes.\n")
    for row in result["rows"]:
        print(f"  Shield {row['shield_effectiveness']:.0%}:")
        print(f"    {'spy model':<28} | {'pairings broken':>15} | {'nights read':>11}")
        for spy in result["spies"]:
            cell = row[spy]
            print(f"    {SPY_LABELS[spy]:<28} | {cell['pairings_broken_percent']:>14}% | {cell['nights_read_percent']:>10}%")
        print()
    print("""  Reading: with a spy that lives next door (fixed position), the shield does not
  protect a few patients a little, it protects most patients fully and leaves the
  rest FULLY exposed (every night). For that spy, "pairings broken" is simply
  100% minus the shield's effectiveness. The independent model hid this.""")


def print_conclusion(a: dict, b: dict, c: dict, d: dict | None = None, e: dict | None = None) -> None:
    """Prints a one-line summary of every scenario and the overall conclusion."""
    print(f"\n{LINE}\nCONCLUSION\n{LINE}")
    last = c["rows"][-1] if c["rows"] else None
    print(f"""
  Scenario A (today):           exposed = {a['attack']['ltk_recovered']}
  Scenario B, implant leg:      exposed = {b['inner_leg']['attack']['ltk_recovered']}
  Scenario B, hospital leg:     exposed = {b['outer_leg']['attack']['ltk_recovered']}""")
    if last:
        print(f"  Scenario C, {last['year']} years same key: {last['readings_exposed']} nights exposed")
    if d:
        for row in d["rows"]:
            print(f"  Scenario D, shield {row['shield_effectiveness']:.0%}: "
                  f"{row['pairings_broken_percent']}% pairings broken, {row['nights_read_percent']}% nights read")
    if e:
        for row in e["rows"]:
            fixed = row["fixed_position"]
            print(f"  Scenario E, shield {row['shield_effectiveness']:.0%}, spy in a fixed good spot: "
                  f"{fixed['pairings_broken_percent']}% pairings broken, {fixed['nights_read_percent']}% nights read")
    print("""
  The Guardian protects the hospital leg with ML-KEM. The implant leg still
  uses ECDH: only the shield can keep the recorder from getting what Shor
  needs, and only if it is very effective. Against a well-placed spy the
  shield's effectiveness is directly the share of patients protected, so it
  must be close to 100%. Whether a real shield can reach that is the open
  question of this study.
""")
