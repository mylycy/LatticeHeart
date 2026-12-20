"""
dataset.py
==========
Builds the labeled Phase 4 dataset: one row per patient per day, with what
the Guardian could observe and the true label (what really happened).

Columns the detector (Phase 5) may use:
  - radio_*      : counts from the Guardian's radio monitor (monitor.py).
                   Zero if the attack happened while the patient was away
                   from the Guardian (guardian_in_range = 0).
  - telemetry    : what the nightly read returned (battery, heart rate,
                   pacing, lower rate setting, episodes...), plus day-to-day
                   changes (battery_drop, lower_rate_changed).
  - clinic_visit : 1 on clinic days: scheduled follow-ups (every 90 days) and
                   the emergency fix the day after a malicious change. The
                   Guardian can know the appointment calendar, so it is a fair input.

Normal days also contain noise on purpose: legitimate setting changes at the
clinic and, now and then, a harmless unknown device trying one connection.
Columns for evaluation only (never give them to the detector):
  - label, attack_applied

All data is synthetic.
"""
import csv
import random

from latticeheart.attacks.active_attacks import ATTACKS, CLINIC, Day, clinic_setup, clinic_visit
from latticeheart.devices import Air, Guardian, Implant, Shield
from latticeheart.detection.monitor import radio_features
from latticeheart.core.protocol import QuantumOracle

CLINIC_EVERY_DAYS = 90
GUARDIAN_IN_RANGE_CHANCE = 0.85   # share of attacks that happen near the Guardian
BENIGN_NOISE_CHANCE = 0.03        # a harmless unknown device tries one connection (e.g. a phone scanning)

FEATURE_COLUMNS = [
    "radio_connect_requests", "radio_pairing_requests", "radio_commands", "radio_clinic_packets",
    "radio_unknown_devices", "radio_failed_encryptions", "radio_rejections",
    "battery_percent", "battery_drop", "heart_rate_avg_bpm", "heart_rate_min_bpm", "heart_rate_max_bpm",
    "pacing_percent", "lower_rate_bpm", "lower_rate_changed", "lead_impedance_ohms", "episodes",
    "clinic_visit", "guardian_in_range",
]
COLUMNS = ["patient", "day"] + FEATURE_COLUMNS + ["label", "attack_applied"]


def simulate_patient(patient: int, days: int, rng: random.Random, attack_rate: float = 0.05,
                     attack_types: list[str] | None = None, pairing_open: bool = True) -> list[dict]:
    """Simulates one patient for `days` days and returns the dataset rows."""
    attack_types = attack_types or list(ATTACKS)
    hospital_key = b"\x00" * 1184  # the dataset skips sealing, so no real hospital key is needed
    implant = Implant(seed=rng.randrange(1 << 30), pairing_open=pairing_open)
    guardian = Guardian(hospital_key, Shield(implant.name, 0.9, random.Random(rng.randrange(1 << 30))))
    world = Day(implant=implant, air=Air(), rng=rng, oracle=QuantumOracle())

    clinic_setup(world)
    guardian.pair_with_implant(Air(), implant)

    rows = []
    previous_battery = previous_rate = None
    restore_rate_tomorrow = None
    for day in range(1, days + 1):
        if restore_rate_tomorrow is not None:  # the clinic undoes yesterday's malicious change
            implant.lower_rate_bpm, restore_rate_tomorrow = restore_rate_tomorrow, None
            emergency_clinic = True
        else:
            emergency_clinic = False

        observed = []
        label, applied, in_range = "normal", 0, 1
        is_clinic = int(day % CLINIC_EVERY_DAYS == 0 or emergency_clinic)

        if is_clinic and not emergency_clinic:
            world.air = Air()
            clinic_visit(world)
            observed += world.air.delivered.pdus
        elif not is_clinic and rng.random() < attack_rate:
            label = rng.choice(attack_types)
            rate_before = implant.lower_rate_bpm
            world.air = Air()
            result = ATTACKS[label](world)
            applied = int(result.get("applied", result.get("bonded", label in ("battery_drain", "passive_recording", "stealthy_drain"))))
            if label == "malicious_command" and applied:
                restore_rate_tomorrow = rate_before
            in_range = int(rng.random() < GUARDIAN_IN_RANGE_CHANCE)
            if in_range:
                observed += world.air.delivered.pdus

        elif rng.random() < BENIGN_NOISE_CHANCE:
            world.air = Air()
            implant.accept_connection(world.air, f"Unknown-{rng.randrange(1 << 16):04x}", world.next_session())
            observed += world.air.delivered.pdus

        night_air = Air()
        guardian.nightly_exchange(night_air, implant, day, seal=False)
        reading = guardian.last_reading

        row = {"patient": patient, "day": day}
        row.update(radio_features(observed, implant.name, guardian.name, CLINIC))
        row.update({
            "battery_percent": reading.battery_percent,
            "battery_drop": round(previous_battery - reading.battery_percent, 3) if previous_battery else 0.0,
            "heart_rate_avg_bpm": reading.heart_rate_avg_bpm,
            "heart_rate_min_bpm": reading.heart_rate_min_bpm,
            "heart_rate_max_bpm": reading.heart_rate_max_bpm,
            "pacing_percent": reading.pacing_percent,
            "lower_rate_bpm": reading.lower_rate_bpm,
            "lower_rate_changed": int(previous_rate is not None and reading.lower_rate_bpm != previous_rate),
            "lead_impedance_ohms": reading.lead_impedance_ohms,
            "episodes": len(reading.episodes),
            "clinic_visit": is_clinic,
            "guardian_in_range": in_range,
            "label": label,
            "attack_applied": applied,
        })
        rows.append(row)
        previous_battery, previous_rate = reading.battery_percent, reading.lower_rate_bpm
    return rows


def build_dataset(patients: int = 50, days: int = 365, attack_rate: float = 0.05, seed: int = 1,
                  pairing_open: bool = True) -> list[dict]:
    """Simulates every patient and returns all rows together."""
    rng = random.Random(seed)
    rows = []
    for patient in range(1, patients + 1):
        rows += simulate_patient(patient, days, rng, attack_rate, pairing_open=pairing_open)
    return rows


def write_csv(rows: list[dict], path: str) -> None:
    """Saves the rows to a CSV file, with the columns in a fixed order."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
