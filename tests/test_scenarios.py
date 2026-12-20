"""End-to-end checks of the research scenarios."""
from latticeheart.scenarios import scenario_a_today, scenario_b_guardian, scenario_c_years_same_key


def test_scenario_a_is_exposed_and_attacker_reads_exact_data():
    result = scenario_a_today(seed=1)
    assert result["attack"]["ltk_recovered"]
    assert result["attack"]["readings"][0] == result["sent"]


def test_scenario_b_only_hospital_leg_is_protected():
    result = scenario_b_guardian(seed=1)
    assert result["inner_leg"]["attack"]["ltk_recovered"]
    assert not result["outer_leg"]["attack"]["ltk_recovered"]


def test_scenario_c_one_pairing_exposes_every_night():
    result = scenario_c_years_same_key(years=2, checkpoints=(1, 2), seed=1)
    assert result["ltk_recovered"]
    assert [row["readings_exposed"] for row in result["rows"]] == [365, 730]
    assert all(row["pairings_to_break"] == 1 for row in result["rows"])
