"""
run_scenarios.py
================
Runs every scenario and prints the report.

Usage:
    python scripts/run_scenarios.py
"""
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


def main() -> None:
    """Runs scenarios A to G one after the other and prints each report."""
    print("=" * 72)
    print("LatticeHeart - BLE pacemaker pairing vs a future quantum attacker (simulation)")
    print("=" * 72)

    a = scenario_a_today()
    report.print_scenario_a(a)

    b = scenario_b_guardian()
    report.print_scenario_b(b)

    c = scenario_c_years_same_key(years=10)
    report.print_scenario_c(c)

    d = scenario_d_shield()
    report.print_scenario_d(d)

    e = scenario_e_spy_position()
    report.print_scenario_e(e)

    f = scenario_f_physical_radio()
    report.print_scenario_f(f)

    g = scenario_g_hopping()
    report.print_scenario_g(g)

    report.print_conclusion(a, b, c, d, e, f, g)


if __name__ == "__main__":
    main()
