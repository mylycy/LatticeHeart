"""
results.py
==========
Phase 6: puts every experiment together in one table that answers the
study's question:

    Can an external device (the Guardian) protect people who already have
    a Bluetooth pacemaker, or does the last radio hop (implant <-> Guardian)
    make that impossible?

Columns (each one adds a layer on top of the previous one):
  no_guardian   the implant talks directly to a phone app (today)
  crypto_only   Guardian with ML-KEM to the hospital, no shield, no detector
  plus_shield   + radio shield during every exchange the Guardian starts
  plus_ai       + per-patient anomaly detector watching radio and telemetry

Each row also says whether the attack works at all ("works"): for active
attacks this depends only on the implant (open vs closed pairing), never on
the Guardian, which is read-only.

Every number comes from running the simulator, except where a cell says
"assumed". All data is synthetic.
"""
from latticeheart.attacks.active_attacks import ATTACKS
from latticeheart.detection.dataset import build_dataset
from latticeheart.detection.detectors import PatientBaseline, RuleDetector, compare_detectors
from latticeheart.experiments.scenarios import guardian_full_night, scenario_d_shield

LAYERS = ["no_guardian", "crypto_only", "plus_shield", "plus_ai"]
ACTIVE_ATTACKS = [a for a in ATTACKS if a != "passive_recording"]


def attack_success(rows: list[dict]) -> dict:
    """Share of attack days where the attack worked, per attack type."""
    success = {}
    for label in ATTACKS:
        days = [r for r in rows if r["label"] == label]
        success[label] = round(100 * sum(r["attack_applied"] for r in days) / len(days), 1) if days else None
    return success


def build_final_table(shield_effectiveness: float = 0.9, patients: int = 50, days: int = 365,
                      trials: int = 1000, seed: int = 1) -> dict:
    """Runs every experiment needed for the table and returns cells plus the raw numbers."""
    # 1. Passive quantum recorder on the implant <-> Guardian radio hop (Scenario D).
    shield = scenario_d_shield(levels=(0.0, shield_effectiveness), trials=trials, seed=seed)["rows"]
    nights_no_shield, nights_shield = shield[0]["nights_read_percent"], shield[1]["nights_read_percent"]
    broken_shield = shield[1]["pairings_broken_percent"]
    # Same shield against a spy in a fixed, good spot (Scenario E): the pessimistic side.
    fixed = scenario_d_shield(levels=(shield_effectiveness,), trials=trials, seed=seed, spy="fixed_position")["rows"][0]

    # 2. Phone uploads to the hospital, recorded and attacked later.
    flow = guardian_full_night(seed=seed, days=5, shield_effectiveness=shield_effectiveness)["attack"]
    opened = round(100 * flow.sealed_packets_opened / flow.sealed_packets_recorded, 1)

    # 3. Active attacks: do they work (open vs closed pairing), and are they detected?
    labels = ["normal", *ATTACKS]
    open_rows = build_dataset(patients, days, seed=seed, pairing_open=True)
    closed_rows = build_dataset(patients, days, seed=seed, pairing_open=False)
    works_open, works_closed = attack_success(open_rows), attack_success(closed_rows)
    detection = compare_detectors(open_rows, labels)["results"]
    ai, rules = detection[PatientBaseline.name], detection[RuleDetector.name]

    table = {
        "passive_recorder_nights_read": {
            "works": "always (it only listens)",
            "no_guardian": f"{nights_no_shield:g}% of nights read",
            "crypto_only": f"{nights_no_shield:g}% of nights read",
            "plus_shield": f"{nights_shield:g}% of nights read ({broken_shield:g}% of pairings broken); "
                           f"spy in a fixed good spot: {fixed['nights_read_percent']:g}%",
            "plus_ai": "same as + shield (not seen)",
        },
        "recorded_phone_uploads_opened": {
            "works": "always (it only listens)",
            "no_guardian": "exposed (assumed: today's apps use classical TLS)",
            "crypto_only": f"{opened:g}% opened (ML-KEM assumed safe from Shor)",
            "plus_shield": f"{opened:g}% opened (ML-KEM assumed safe from Shor)",
            "plus_ai": f"{opened:g}% opened (ML-KEM assumed safe from Shor)",
        },
    }
    def pct(value) -> str:
        """Formats a percentage, or '-' when there was no data."""
        return "-" if value is None else f"{value:g}%"

    for label in ACTIVE_ATTACKS:
        seen_ai, seen_rules = ai.get(label, {}).get("percent"), rules.get(label, {}).get("percent")
        table[label] = {
            "works": f"{pct(works_open[label])} / {pct(works_closed[label])}",
            "no_guardian": "not seen",
            "crypto_only": "not seen",
            "plus_shield": "not seen",
            "plus_ai": f"seen {pct(seen_ai)} (rules: {pct(seen_rules)})",
        }
    return {
        "shield_effectiveness": shield_effectiveness,
        "table": table,
        "false_alarms_per_patient_year": {
            "ai": ai.get("normal", {}).get("false_alarms_per_patient_year"),
            "rules": rules.get("normal", {}).get("false_alarms_per_patient_year"),
        },
        "raw": {
            "scenario_d": shield,
            "scenario_d_fixed_spy": fixed,
            "sealed_packets": {"recorded": flow.sealed_packets_recorded, "opened": flow.sealed_packets_opened},
            "attack_success_open_pairing": works_open,
            "attack_success_closed_pairing": works_closed,
            "detection": detection,
        },
    }
