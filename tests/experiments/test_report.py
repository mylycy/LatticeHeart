"""Tests for the printing layer: each function runs and prints the key facts."""
from latticeheart.experiments import report
from latticeheart.experiments.scenarios import (
    scenario_a_today,
    scenario_b_guardian,
    scenario_c_years_same_key,
    scenario_d_shield,
    scenario_e_spy_position,
    scenario_f_physical_radio,
    scenario_g_hopping,
)


def test_every_report_prints_its_scenario(capsys):
    """Runs small versions of A-G and checks the headline of each printed section."""
    a, b = scenario_a_today(seed=1), scenario_b_guardian(seed=1)
    c = scenario_c_years_same_key(years=1, checkpoints=(1,), seed=1)
    d = scenario_d_shield(levels=(0.0, 1.0), trials=5, nights=2)
    report.print_scenario_a(a)
    report.print_scenario_b(b)
    report.print_scenario_c(c)
    report.print_scenario_d(d)
    e = scenario_e_spy_position(levels=(0.9,), trials=5, nights=2)
    report.print_scenario_e(e)
    f = scenario_f_physical_radio(distances=(3.0,), jam_levels=(0.0,), body_losses=(25.0,), trials=3, nights=2)
    report.print_scenario_f(f)
    g = scenario_g_hopping(trials=3, nights=2)
    report.print_scenario_g(g)
    report.print_conclusion(a, b, c, d, e, f, g)
    out = capsys.readouterr().out
    for text in ("SCENARIO A", "SCENARIO B", "SCENARIO C", "SCENARIO D", "SCENARIO E", "fixed good spot", "SCENARIO F", "self-interference", "SCENARIO G", "3 cheap sniffers", "Scenario G", "CONCLUSION",
                 "rebuilt the key", "could NOT rebuild the key", "365", "ASSUMPTION"):
        assert text in out


def test_conclusion_works_without_scenario_d(capsys):
    """Scenario D is optional in the conclusion."""
    a, b = scenario_a_today(seed=2), scenario_b_guardian(seed=2)
    c = scenario_c_years_same_key(years=1, checkpoints=(1,), seed=2)
    report.print_conclusion(a, b, c)
    assert "Scenario D" not in capsys.readouterr().out
