"""End-to-end checks of the research scenarios."""
from latticeheart.experiments.scenarios import scenario_a_today, scenario_b_guardian, scenario_c_years_same_key


def test_scenario_a_is_exposed_and_attacker_reads_exact_data():
    """Today's setup: the attacker reads exactly what was sent."""
    result = scenario_a_today(seed=1)
    assert result["attack"]["ltk_recovered"]
    assert result["attack"]["readings"][0] == result["sent"]


def test_scenario_b_only_hospital_leg_is_protected():
    """Guardian: the implant leg is still exposed, the hospital leg is not."""
    result = scenario_b_guardian(seed=1)
    assert result["inner_leg"]["attack"]["ltk_recovered"]
    assert not result["outer_leg"]["attack"]["ltk_recovered"]


def test_scenario_c_one_pairing_exposes_every_night():
    """Breaking one pairing opens every night recorded under it."""
    result = scenario_c_years_same_key(years=2, checkpoints=(1, 2), seed=1)
    assert result["ltk_recovered"]
    assert [row["readings_exposed"] for row in result["rows"]] == [365, 730]
    assert all(row["pairings_to_break"] == 1 for row in result["rows"])


def test_scenario_c_skips_checkpoints_beyond_the_simulated_years():
    """Asking for year 10 in a 1-year run just leaves that row out."""
    result = scenario_c_years_same_key(years=1, checkpoints=(1, 10), seed=1)
    assert [row["year"] for row in result["rows"]] == [1]


def test_scenario_d_returns_one_row_per_level():
    """Each shield level gets its own row, with 0% shield always fully exposed."""
    from latticeheart.experiments.scenarios import scenario_d_shield
    rows = scenario_d_shield(levels=(0.0, 0.5), trials=20, nights=2)["rows"]
    assert [r["shield_effectiveness"] for r in rows] == [0.0, 0.5]
    assert rows[0]["pairings_broken_percent"] == 100.0 and rows[0]["nights_read_percent"] == 100.0


def test_guardian_full_night_logs_shield_on_and_off_in_pairs():
    """Every "shield ON" in the Guardian log is followed by a "shield OFF"."""
    from latticeheart.experiments.scenarios import guardian_full_night
    log = guardian_full_night(seed=3, days=2)["guardian_log"]
    states = [line for line in log if line.startswith("shield")]
    assert states == ["shield ON", "shield OFF"] * 3


def test_scenario_g_hopping_does_not_hide_from_good_spies():
    """Without a shield, three sniffers and a wideband radio record everything; a parked radio gets no pairing."""
    from latticeheart.experiments.scenarios import scenario_g_hopping
    r = scenario_g_hopping(channel_counts=(37,), trials=60, nights=3)
    rows = {(row["shield"], row["spy"]): row for row in r["rows"]}
    for spy in ("three_dongles", "wideband"):
        assert rows[(False, spy)]["pairings_broken_percent"] == 100.0
        assert rows[(False, spy)]["nights_readable_later_percent"] == 100.0
        assert rows[(True, spy)]["pairings_broken_percent"] < 100.0
    assert rows[(False, "parked")]["pairings_broken_percent"] == 0.0
    assert 10 < rows[(False, "one_dongle")]["pairings_broken_percent"] < 60
    assert r["jam_power_saving_db"] == {37: 15.7}
    assert 1000 < r["one_dongle_follow_delay_ms"]["median"] < 10000
