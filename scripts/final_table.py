"""
final_table.py
==============
Phase 6: runs every experiment and prints the final table (attack x
protection layer), then the answer to the study's question.

Usage:
    python scripts/final_table.py
    python scripts/final_table.py --shield 0.5          # a weaker shield
    python scripts/final_table.py --markdown            # table as Markdown
    python scripts/final_table.py --json results.json   # everything as JSON
"""
import argparse
import json

from latticeheart.experiments.results import LAYERS, build_final_table

COLUMN_TITLES = {"works": "Does it work? (open / closed pairing)"}
LAYER_TITLES = {
    "no_guardian": "No Guardian (today)",
    "crypto_only": "Guardian: crypto only",
    "plus_shield": "+ shield",
    "plus_ai": "+ AI detector",
}
ROW_TITLES = {
    "passive_recorder_nights_read": "Silent quantum recorder (radio)",
    "recorded_phone_uploads_opened": "Recorded phone uploads",
    "fake_pairing": "Fake pairing",
    "battery_drain": "Battery drain",
    "malicious_command": "Malicious command",
    "replay": "Replay",
    "stealthy_drain": "Stealthy drain",
}


def print_text(result: dict) -> None:
    """Prints the table one row at a time, with every layer on its own line."""
    for row, cells in result["table"].items():
        print(f"\n{ROW_TITLES[row]}  -  works: {cells['works']}")
        for layer in LAYERS:
            print(f"  {LAYER_TITLES[layer]:24} {cells[layer]}")


def print_markdown(result: dict) -> None:
    """Prints the same table as Markdown, ready to paste into the README or the study."""
    print(f"| Attack | {COLUMN_TITLES['works']} | " + " | ".join(LAYER_TITLES[l] for l in LAYERS) + " |")
    print("|---" * (len(LAYERS) + 2) + "|")
    for row, cells in result["table"].items():
        print(f"| {ROW_TITLES[row]} | {cells['works']} | " + " | ".join(cells[l] for l in LAYERS) + " |")


def print_answer(result: dict) -> None:
    """Prints the answer to the research question, based on the numbers above."""
    fa = result["false_alarms_per_patient_year"]
    fixed = result["raw"]["scenario_d_fixed_spy"]
    print(f"""
ANSWER (shield effectiveness assumed {result['shield_effectiveness']:.0%}, synthetic data)

  Yes, largely, but not completely.
  - Guardian -> hospital: protected. ML-KEM-768 sealed packets were never opened.
  - Implant -> Guardian: still ECDH. The Guardian alone changes nothing here; only the
    shield can keep a recorder from getting what Shor's algorithm needs, and only if
    a real shield is as effective as assumed. Against a spy in a fixed good spot,
    {fixed['pairings_broken_percent']:g}% of patients stay fully exposed (every night): the shield
    has to be close to 100% effective. That is the open question.
  - Active attacks are NOT prevented: the Guardian is read-only and cannot change the
    implant's rules. Whether they work depends on the implant (open vs closed pairing).
    The AI detector only gives warning ({fa['ai']} false alarms per patient-year here;
    rules: {fa['rules']}). Simple rules catch the known attacks just as well; the
    per-patient model adds value against attacks designed to slip under fixed rules.
  - Nothing detects a silent recorder.
""")


def main() -> None:
    """Reads the options, builds the final table and prints it with the answer."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shield", type=float, default=0.9, help="assumed shield effectiveness 0..1")
    parser.add_argument("--markdown", action="store_true", help="print the table as Markdown")
    parser.add_argument("--json", metavar="FILE", help="also save everything as JSON")
    args = parser.parse_args()

    result = build_final_table(shield_effectiveness=args.shield)
    print("FINAL TABLE - attack x protection layer (each column adds to the previous one)")
    print_markdown(result) if args.markdown else print_text(result)
    print_answer(result)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
        print(f"Saved results to {args.json}")


if __name__ == "__main__":
    main()
