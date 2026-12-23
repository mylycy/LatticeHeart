"""
placement.py
============
Where should the AI run: on the Guardian, on the phone, or in the cloud?

The per-patient AI (PatientBaseline) gives the same answers wherever it
runs. What changes is WHEN it gets each day's data, whether the shield can
be turned on in time, and where the patient's health data ends up.

How data travels in the Guardian design:
  - The Guardian reads the implant every night. It always has the data.
  - The phone only carries packets sealed with ML-KEM for the hospital.
    It gets them when it is near the Guardian.
  - The cloud (hospital server) gets the packets when the phone is near the
    Guardian AND has internet. Packets wait in the Guardian until then.

So the AI on the phone or in the cloud sees a day late whenever the phone
is away or offline. Its order to turn on the shield must also travel back
through the phone. To run on the phone at all, the phone would have to
open the sealed packets, so the health data would sit unsealed on the phone.

Every link chance below is an assumption, not a measurement. Change them
with LinkAssumptions to see how the answer moves.

Also here: chip_budget(), a rough estimate of the memory and work the AI
needs, compared with two common Bluetooth chips.
"""
import random
from dataclasses import dataclass, replace

from latticeheart.detection.detectors import MODEL_COLUMNS, SETTING_DEPENDENT, PatientBaseline

PLACEMENTS = ("guardian", "phone", "cloud")
BYTES_PER_NUMBER = 4      # one daily value stored as a 4-byte number
ALERT_BYTES = 32          # one alert message: day, column, score, a few flags


@dataclass(frozen=True)
class LinkAssumptions:
    """Guesses about how often the links work. All are per night."""

    phone_near_chance: float = 0.90    # phone is near the Guardian at night
    internet_chance: float = 0.95      # phone has internet that night
    outage_chance: float = 0.01        # a multi-day outage starts (trip, lost or broken phone)
    outage_days: tuple[int, int] = (3, 7)

    def with_(self, **changes) -> "LinkAssumptions":
        """Returns a copy with some values changed."""
        return replace(self, **changes)


def link_calendar(days: int, links: LinkAssumptions, rng: random.Random) -> dict[str, list[bool]]:
    """
    Draws, for each night, whether the phone was near the Guardian and
    whether it had internet. During an outage the phone is neither.
    Returns {"phone": [...], "cloud": [...]}: True when that host can get the data that night.
    """
    phone, cloud = [], []
    outage_left = 0
    for _ in range(days):
        if outage_left == 0 and rng.random() < links.outage_chance:
            outage_left = rng.randint(*links.outage_days)
        if outage_left:
            outage_left -= 1
            near = online = False
        else:
            near = rng.random() < links.phone_near_chance
            online = rng.random() < links.internet_chance
        phone.append(near)
        cloud.append(near and online)
    return {"phone": phone, "cloud": cloud}


def arrival_days(available: list[bool]) -> list[int | None]:
    """
    For each day, the first night (same day or later) the host gets that
    day's data. None if it never arrives before the simulation ends.
    """
    out: list[int | None] = [None] * len(available)
    next_ok = None
    for day in range(len(available) - 1, -1, -1):
        if available[day]:
            next_ok = day
        out[day] = next_ok
    return out


def attack_episodes(decisions: list[tuple[dict, tuple[bool, str]]]) -> list[dict]:
    """
    Groups consecutive days of the same active attack on the same patient.
    Keeps the first day the AI alerted (by its own logic, before any delay).
    Passive recording is left out: no AI can see it.
    """
    episodes: list[dict] = []
    current = None
    for row, (alert, _) in decisions:
        label = row["label"]
        if label in ("normal", "passive_recording"):
            current = None
            continue
        key = (row["patient"], label)
        if current is None or current["key"] != key or row["day"] != current["last_day"] + 1:
            current = {"key": key, "patient": row["patient"], "label": label, "first_day": row["day"],
                       "last_day": row["day"], "first_alert_day": None}
            episodes.append(current)
        current["last_day"] = row["day"]
        if alert and current["first_alert_day"] is None:
            current["first_alert_day"] = row["day"]
    for e in episodes:
        del e["key"]
    return episodes


def compare_placements(decisions: list[tuple[dict, tuple[bool, str]]], days: int,
                       links: LinkAssumptions | None = None, seed: int = 1) -> dict:
    """
    Replays the AI's own decisions as if it ran in each place.

    `decisions` are the per-patient AI's (row, (alert, reason)) for the test
    days. For each attack the AI caught, it measures how many nights late the
    alert (and the automatic shield) would come in each place.
    Returns per-place delays, missed attacks, data leaving the Guardian and
    whether it works offline.
    """
    links = links or LinkAssumptions()
    rng = random.Random(seed)
    patients = sorted({row["patient"] for row, _ in decisions})
    arrivals = {}
    for p in patients:
        calendar = link_calendar(days, links, rng)
        arrivals[p] = {place: arrival_days(calendar[place]) for place in ("phone", "cloud")}

    episodes = attack_episodes(decisions)
    caught = [e for e in episodes if e["first_alert_day"] is not None]
    alerts_per_year = sum(alert for _, (alert, _) in decisions) / max(1, len(decisions)) * 365
    result = {"links": links.__dict__ | {"outage_days": list(links.outage_days)},
              "attack_episodes": len(episodes), "caught_by_ai": len(caught), "places": {}}

    for place in PLACEMENTS:
        delays, too_late, never = [], 0, 0
        for e in caught:
            day = e["first_alert_day"]
            if place == "guardian":
                when = day
            else:
                arrived = arrivals[e["patient"]][place][day - 1]   # days are counted from 1
                when = None if arrived is None else arrived + 1
            if when is None:
                never += 1
                continue
            delays.append(when - day)
            if when > e["last_day"]:
                too_late += 1   # the attack was already over when the alert came
        same_night = sum(d == 0 for d in delays)
        unsealed = place != "guardian"
        result["places"][place] = {
            "same_night_percent": round(100 * same_night / max(1, len(caught)), 1),
            "average_delay_nights": round(sum(delays) / len(delays), 2) if delays else None,
            "worst_delay_nights": max(delays) if delays else None,
            "alert_after_attack_ended_percent": round(100 * too_late / max(1, len(caught)), 1),
            "alert_never_arrived": never,
            "health_bytes_leaving_guardian_per_year": (
                365 * len(MODEL_COLUMNS) * BYTES_PER_NUMBER if unsealed else round(alerts_per_year * ALERT_BYTES)),
            "health_data_unsealed_outside_guardian": unsealed,
            "works_without_internet": place != "cloud",
            "sees_radio_live": place == "guardian",
        }
    return result


# Two common Bluetooth chips, from the maker's (Nordic Semiconductor) product pages.
CHIPS = {
    "nRF52840 (mid-range Bluetooth chip)": {"ram_bytes": 256 * 1024, "flash_bytes": 1024 * 1024, "mhz": 64},
    "nRF52805 (smallest Bluetooth chip)": {"ram_bytes": 24 * 1024, "flash_bytes": 192 * 1024, "mhz": 64},
}
CYCLES_PER_FLOAT_OP = 14     # worst case on this class of chip (a division); most operations are 1 cycle
CYCLES_PER_COMPARE = 5       # one step of sorting, with memory access


def chip_budget(baseline_days: int = 60, forest_bytes: int | None = None) -> dict:
    """
    Rough memory and work for the per-patient AI on a small chip.

    Memory: the model itself (median + spread per column), the days kept
    while learning, and the 14 days kept to re-learn after a clinic visit.
    Work: the daily check (subtract, divide, compare for each column) and
    the one-time learning (sorting each column twice to find the medians).
    These are estimates from counting operations, not measurements on a chip.
    """
    columns = len(MODEL_COLUMNS)
    model = PatientBaseline().size_bytes()
    learning_buffer = baseline_days * columns * BYTES_PER_NUMBER
    relearn_buffer = PatientBaseline.RELEARN_DAYS * len(SETTING_DEPENDENT) * BYTES_PER_NUMBER
    peak_ram = model + learning_buffer + relearn_buffer

    daily_ops = columns * 4                                   # subtract, absolute value, divide, compare
    daily_cycles = daily_ops * CYCLES_PER_FLOAT_OP
    n = baseline_days
    sort_steps = int(n * max(1, n.bit_length()))              # about n x log2(n) per sort
    learn_cycles = columns * 2 * sort_steps * CYCLES_PER_COMPARE

    chips = {}
    for name, chip in CHIPS.items():
        hz = chip["mhz"] * 1_000_000
        entry = {
            "ram_bytes": chip["ram_bytes"],
            "ai_share_of_ram_percent": round(100 * peak_ram / chip["ram_bytes"], 2),
            "daily_check_microseconds": round(daily_cycles / hz * 1e6, 1),
            "learning_milliseconds": round(learn_cycles / hz * 1e3, 2),
        }
        if forest_bytes:
            entry["global_forest_share_of_ram_percent"] = round(100 * forest_bytes / chip["ram_bytes"], 1)
            entry["global_forest_fits_in_flash"] = forest_bytes <= chip["flash_bytes"]
        chips[name] = entry
    return {"model_bytes": model, "learning_buffer_bytes": learning_buffer, "relearn_buffer_bytes": relearn_buffer,
            "peak_ram_bytes": peak_ram, "daily_operations": daily_ops, "daily_cycles": daily_cycles,
            "learning_cycles": learn_cycles, "global_forest_bytes": forest_bytes, "chips": chips}
