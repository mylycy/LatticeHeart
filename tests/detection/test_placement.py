"""Tests for where the AI runs (Guardian, phone or cloud) and the chip estimate."""
import random

from latticeheart.detection.placement import (CHIPS, LinkAssumptions, arrival_days, attack_episodes,
                                              chip_budget, compare_placements, link_calendar)


def day(patient: int, number: int, label: str = "normal") -> dict:
    """A test row with only the fields placement.py reads."""
    return {"patient": patient, "day": number, "label": label}


def test_arrival_days_wait_for_the_next_good_night():
    """Data from a bad night arrives on the next good night; after the last good night it never arrives."""
    assert arrival_days([True, False, False, True, False]) == [0, 3, 3, 3, None]


def test_link_calendar_cloud_needs_phone_and_internet():
    """The cloud only gets data on nights the phone is near and online; always-on links give every night."""
    always = LinkAssumptions(phone_near_chance=1, internet_chance=1, outage_chance=0)
    assert link_calendar(10, always, random.Random(1)) == {"phone": [True] * 10, "cloud": [True] * 10}
    offline = always.with_(internet_chance=0)
    calendar = link_calendar(10, offline, random.Random(1))
    assert all(calendar["phone"]) and not any(calendar["cloud"])


def test_outage_blocks_both_phone_and_cloud():
    """During an outage neither the phone nor the cloud gets anything."""
    calendar = link_calendar(5, LinkAssumptions(outage_chance=1, outage_days=(5, 5)), random.Random(1))
    assert not any(calendar["phone"]) and not any(calendar["cloud"])


def test_attack_episodes_group_days_and_skip_passive_recording():
    """Two attack days in a row are one attack; passive recording is never counted."""
    decisions = [(day(1, 1, "battery_drain"), (False, "")), (day(1, 2, "battery_drain"), (True, "")),
                 (day(1, 3), (False, "")), (day(1, 4, "passive_recording"), (False, "")),
                 (day(2, 4, "battery_drain"), (False, ""))]
    episodes = attack_episodes(decisions)
    assert [(e["patient"], e["first_day"], e["last_day"], e["first_alert_day"]) for e in episodes] == [
        (1, 1, 2, 2), (2, 4, 4, None)]


def test_guardian_is_never_late_and_offline_cloud_never_alerts():
    """On the Guardian the alert is the same night; with no internet the cloud never gets the data."""
    decisions = [(day(1, 1), (False, "")), (day(1, 2, "fake_pairing"), (True, "")), (day(1, 3), (False, ""))]
    offline = LinkAssumptions(phone_near_chance=1, internet_chance=0, outage_chance=0)
    places = compare_placements(decisions, 3, offline)["places"]
    assert places["guardian"]["same_night_percent"] == 100.0
    assert places["phone"]["same_night_percent"] == 100.0
    assert places["cloud"]["alert_never_arrived"] == 1 and places["cloud"]["average_delay_nights"] is None
    assert places["phone"]["health_data_unsealed_outside_guardian"]
    assert not places["guardian"]["health_data_unsealed_outside_guardian"]
    assert not places["cloud"]["works_without_internet"]


def test_phone_alert_depends_on_the_phone_being_near():
    """With the phone near, the alert is on time; with the phone never near, it never arrives."""
    decisions = [(day(1, 1, "replay"), (True, ""))]
    near = LinkAssumptions(phone_near_chance=1, internet_chance=1, outage_chance=0)
    result = compare_placements(decisions, 1, near)
    assert result["places"]["phone"]["alert_after_attack_ended_percent"] == 0.0
    flaky = LinkAssumptions(phone_near_chance=0, internet_chance=1, outage_chance=0)
    assert compare_placements(decisions, 1, flaky)["places"]["phone"]["alert_never_arrived"] == 1


def test_chip_budget_fits_the_small_ai_but_not_the_big_model():
    """The per-patient AI uses a few KB; the global forest does not fit the smallest chip's memory."""
    budget = chip_budget(60, forest_bytes=227_680)
    assert budget["peak_ram_bytes"] == 96 + 60 * 12 * 4 + 14 * 3 * 4
    small = budget["chips"]["nRF52805 (smallest Bluetooth chip)"]
    assert small["ai_share_of_ram_percent"] < 20 and small["global_forest_share_of_ram_percent"] > 100
    assert not small["global_forest_fits_in_flash"]
    assert len(budget["chips"]) == len(CHIPS)
    assert "global_forest_share_of_ram_percent" not in chip_budget(60)["chips"]["nRF52805 (smallest Bluetooth chip)"]
