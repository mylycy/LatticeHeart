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


def print_scenario_f(result: dict) -> None:
    """Prints Scenario F: the shield with a physical radio model."""
    st = result["setup"]
    print(f"\n{LINE}\n{result['name'].upper()}\n{LINE}")
    print(f"  {result['trials']} simulated patients per cell, {result['nights']} nights each.")
    print(f"  Assumptions: implant {st.implant_tx_dbm:g} dBm, body loss {st.body_loss_db:g} dB, Guardian worn "
          f"{st.guardian_offset_m:g} m from the implant,")
    print(f"  spy in its best spot (far side) with a {st.spy_antenna_gain_db:g} dB antenna, needs SINR "
          f">= {st.spy_required_sinr_db:g} dB, fading: shadowing {st.shadowing_sigma_db:g} dB + Rayleigh.\n")
    print("  1) Without any shield, can the spy hear the implant?")
    print(f"    {'distance':>8} | {'average SNR':>11} | {'packets recorded':>16}")
    for row in result["no_shield"]:
        print(f"    {row['distance_m']:>6g} m | {row['snr_db']:>8} dB | {row['packets_recorded_percent']:>15}%")
    for rc in result["receivers"]:
        print(f"\n  2) Shield on, spy with {rc['receiver']}:")
        print(f"    {'jam':>7} | {'distance':>8} | {'avg SINR':>8} | {'packets rec.':>12} | "
              f"{'pairings broken':>15} | {'nights read':>11}")
        for row in rc["rows"]:
            print(f"    {row['jam_dbm']:>3g} dBm | {row['distance_m']:>6g} m | {row['sinr_db']:>5} dB | "
                  f"{row['packets_recorded_percent']:>11}% | {row['pairings_broken_percent']:>14}% | "
                  f"{row['nights_read_percent']:>10}%")
    print("\n  3) How much of its own noise must the Guardian cancel to still hear the implant?")
    for row in result["guardian_self_cancel"]:
        print(f"    jam {row['jam_dbm']:>3g} dBm -> {row['needed_db']} dB of self-interference cancellation")
    print("\n  4) The most uncertain number: body loss (spy at 3 m, jam 0 dBm)")
    print(f"    {'body loss':>9} | {'spy receiver':<30} | {'avg SINR':>8} | {'pairings broken':>15} | "
          f"{'nights read':>11} | {'Guardian must cancel':>20}")
    for row in result["body_loss"]:
        print(f"    {row['body_loss_db']:>6g} dB | {row['receiver']:<30} | {row['sinr_db']:>5} dB | "
              f"{row['pairings_broken_percent']:>14}% | {row['nights_read_percent']:>10}% | "
              f"{row['guardian_self_cancel_needed_db']:>17} dB")
    print("""
  Reading: distance barely matters, because the implant and the Guardian are
  close together and the spy is far from both: their signals weaken together.
  What decides is the margin between the jamming and the implant's signal.
  An ordinary receiver is drowned out; a MIMO receiver that cancels 25 dB of
  jamming wins back most of that margin. More jam power closes the gap, but
  the Guardian then needs 60 to 70 dB of self-interference cancellation to
  still hear the implant, which nobody has shown on a small BLE wearable.""")


HOPPING_SPY_LABELS = {
    "one_dongle": "1 cheap sniffer",
    "three_dongles": "3 cheap sniffers",
    "parked": "radio parked on 1 channel",
    "wideband": "wideband radio (all 80 MHz)",
}


def print_scenario_g(result: dict) -> None:
    """Prints Scenario G: frequency hopping against four kinds of spy."""
    print(f"\n{LINE}\n{result['name'].upper()}\n{LINE}")
    print(f"  {result['trials']} simulated patients per row, a clinic pairing + {result['nights']} nights each,")
    print(f"  Channel Selection Algorithm #{result['csa']}, new random hop parameters for every connection.")
    st = result["shield_setup"]
    print(f"  Shield: the Guardian jams only the current channel; spy with a {st.spy_cancellation_db:g} dB MIMO "
          f"receiver, jam {st.jam_dbm:g} dBm, {st.spy_distance_m:g} m.\n")
    print(f"    {'shield':>6} | {'channels':>8} | {'spy':<28} | {'pairings broken':>15} | {'nights recorded':>15} | "
          f"{'readable later':>14}")
    for row in result["rows"]:
        print(f"    {'on' if row['shield'] else 'off':>6} | {row['channels']:>8} | {HOPPING_SPY_LABELS[row['spy']]:<28} | "
              f"{row['pairings_broken_percent']:>14}% | {row['nights_recorded_percent']:>14}% | "
              f"{row['nights_readable_later_percent']:>13}%")
    delay = result["one_dongle_follow_delay_ms"]
    print(f"\n  A single sniffer that missed the start needs {delay['median'] / 1000:.1f} s (median; 90% within "
          f"{delay['p90'] / 1000:.1f} s) to start following.")
    for channels, saving in result["jam_power_saving_db"].items():
        print(f"  Jamming only the current channel instead of all {channels}: {saving} dB less total noise power "
              f"({10 ** (saving / 10):.0f}x).")
    print("""
  Reading: hopping is not a defense. Its parameters travel in the clear at
  the start of every connection, so three cheap sniffers, or one wideband
  radio, record everything. A single sniffer gets about 1 connection in 3:
  when it misses the start it also misses the keys and the session nonces,
  which come in the first packets. What hopping DOES give the Guardian is
  aim: it knows every next channel, so its shield only has to cover 2 MHz at
  a time, with the same protection as jamming the whole band.""")


def print_conclusion(a: dict, b: dict, c: dict, d: dict | None = None, e: dict | None = None,
                     f: dict | None = None, g: dict | None = None) -> None:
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
    if f:
        for rc in f["receivers"]:
            row = next((r for r in rc["rows"] if r["jam_dbm"] == 0.0 and r["distance_m"] == 3.0), rc["rows"][0])
            print(f"  Scenario F, jam {row['jam_dbm']:g} dBm, spy at {row['distance_m']:g} m, {rc['receiver']}: "
                  f"{row['pairings_broken_percent']}% pairings broken, {row['nights_read_percent']}% nights read")
    if g:
        for row in g["rows"]:
            if row["channels"] == g["rows"][0]["channels"] and row["spy"] in ("three_dongles", "wideband"):
                print(f"  Scenario G, {HOPPING_SPY_LABELS[row['spy']]}, shield {'on' if row['shield'] else 'off'}: "
                      f"{row['pairings_broken_percent']}% pairings broken, "
                      f"{row['nights_readable_later_percent']}% nights readable later")
    print("""
  The Guardian protects the hospital leg with ML-KEM. The implant leg still
  uses ECDH: only the shield can keep the recorder from getting what Shor
  needs, and only if it is very effective. Against a well-placed spy the
  shield's effectiveness is directly the share of patients protected, so it
  must be close to 100%. Whether a real shield can reach that is the open
  question of this study.
""")
