"""Smoke tests: every command-line script runs end to end with small settings."""
import json
import sys

import pytest

import compare_ai_placement
import final_table
import generate_dataset
import run_scenarios
import run_detection
import trace_attacks
import trace_guardian_night
import trace_one_night
import trace_radio_night
import trace_hopping
import test_real_heart


def run(module, monkeypatch, *args):
    """Runs a script's main() as if it was called from the terminal with these arguments."""
    monkeypatch.setattr(sys, "argv", [module.__name__, *args])
    module.main()


def test_run_scenarios_prints_all_scenarios(monkeypatch, capsys):
    """python scripts/run_scenarios.py"""
    run(run_scenarios, monkeypatch)
    out = capsys.readouterr().out
    assert "SCENARIO D" in out and "CONCLUSION" in out


def test_trace_one_night_saves_json(monkeypatch, capsys, tmp_path):
    """python trace_one_night.py --json FILE"""
    path = tmp_path / "trace.json"
    run(trace_one_night, monkeypatch, "--json", str(path))
    data = json.loads(path.read_text())
    assert data["step5_attack"]["matches_original"] is True
    assert "STEP 5" in capsys.readouterr().out


def test_trace_guardian_night_with_and_without_shield(monkeypatch, capsys, tmp_path):
    """With a perfect shield nothing is read; without a shield every night is read."""
    path = tmp_path / "guardian.json"
    run(trace_guardian_night, monkeypatch, "--shield", "1", "--days", "2", "--json", str(path))
    assert json.loads(path.read_text())["attack"]["nights_read"] == 0
    run(trace_guardian_night, monkeypatch, "--shield", "0", "--days", "2", "--json", str(path))
    assert json.loads(path.read_text())["attack"]["nights_read"] == 2
    assert "STEP 4" in capsys.readouterr().out


def test_trace_guardian_night_with_a_spy_in_a_fixed_spot(monkeypatch, capsys, tmp_path):
    """--spy fixed_position: with shield seed 2 this spy is never jammed and reads every night."""
    path = tmp_path / "guardian.json"
    run(trace_guardian_night, monkeypatch, "--spy", "fixed_position", "--shield-seed", "2", "--json", str(path))
    data = json.loads(path.read_text())
    assert data["spy"] == "fixed_position" and data["attack"]["nights_read"] == 3
    assert "spy model: fixed_position" in capsys.readouterr().out


def test_trace_attacks_runs_every_attack(monkeypatch, capsys, tmp_path):
    """python trace_attacks.py --json FILE"""
    path = tmp_path / "attacks.json"
    run(trace_attacks, monkeypatch, "--json", str(path))
    data = json.loads(path.read_text())
    assert {a["attack"] for a in data["attacks"]} == set(trace_attacks.EXPLAIN)


def test_generate_dataset_writes_csv(monkeypatch, capsys, tmp_path):
    """python generate_dataset.py --patients 2 --days 30 --out FILE"""
    path = tmp_path / "sub" / "data.csv"
    run(generate_dataset, monkeypatch, "--patients", "2", "--days", "30", "--out", str(path))
    assert len(path.read_text().splitlines()) == 1 + 2 * 30
    assert "Wrote 60 rows" in capsys.readouterr().out


def test_run_detection_small(monkeypatch, capsys, tmp_path):
    """python run_detection.py with a small dataset still prints every step."""
    path = tmp_path / "det.json"
    run(run_detection, monkeypatch, "--patients", "4", "--days", "90", "--json", str(path))
    assert set(json.loads(path.read_text())["results"]) == {
        "Rules (MedMon-style)", "Per-patient baseline (AI)", "Global Isolation Forest (AI)"}
    assert "STEP 5" in capsys.readouterr().out


def test_run_detection_explains_when_data_is_too_small(monkeypatch):
    """With only baseline days there is nothing to test: a clear error, not a crash."""
    with pytest.raises(ValueError):
        run(run_detection, monkeypatch, "--patients", "4", "--days", "60")


def test_first_examples_picks_one_alert_and_one_miss():
    """The examples list shows the first alert per label and the first miss per attack."""
    row = {"patient": 1, "day": 2, "label": "replay", "guardian_in_range": 1}
    examples = run_detection.first_examples([(row, (True, "why")), (row, (False, "")), (row, (True, "again"))])
    assert examples["replay"].endswith("why") and "missed replay" in examples


def test_final_table_markdown(monkeypatch, capsys, tmp_path):
    """python final_table.py --markdown (small, via a patched builder)."""
    from latticeheart.experiments.results import build_final_table
    monkeypatch.setattr(final_table, "build_final_table",
                        lambda shield_effectiveness: build_final_table(shield_effectiveness, 6, 120, 20))
    run(final_table, monkeypatch, "--markdown")
    out = capsys.readouterr().out
    assert out.count("|") > 40 and "ANSWER" in out
    path = tmp_path / "final.json"
    run(final_table, monkeypatch, "--json", str(path))
    assert "works:" in capsys.readouterr().out
    assert "table" in json.loads(path.read_text())


def test_trace_radio_night_ordinary_vs_mimo_spy(monkeypatch, capsys, tmp_path):
    """Ordinary receiver at default power: nothing recorded. MIMO spy with weak jamming: key rebuilt."""
    run(trace_radio_night, monkeypatch, "--days", "2")
    out = capsys.readouterr().out
    assert "STEP 4" in out and "Could NOT rebuild the key" in out
    path = tmp_path / "radio.json"
    run(trace_radio_night, monkeypatch, "--cancel", "25", "--jam", "-10", "--days", "2", "--json", str(path))
    data = json.loads(path.read_text())
    assert data["ltk_recovered"] is True
    assert len(data["decisions"]) == 10 and data["setup"]["spy_cancellation_db"] == 25.0


def test_compare_ai_placement_small(monkeypatch, capsys, tmp_path):
    """python compare_ai_placement.py with a small dataset prints every step and saves JSON."""
    path = tmp_path / "placement.json"
    run(compare_ai_placement, monkeypatch, "--patients", "4", "--days", "120", "--phone-near", "0.5",
        "--json", str(path))
    data = json.loads(path.read_text())
    assert set(data["placement"]["places"]) == {"guardian", "phone", "cloud"}
    out = capsys.readouterr().out
    assert "STEP 5" in out and "nRF52805" in out
    assert compare_ai_placement.yes_no(True) == "yes" and compare_ai_placement.yes_no(False) == "no"


def test_trace_hopping_prints_every_step(monkeypatch, capsys, tmp_path):
    """python trace_hopping.py shows the connection, the channels and every spy; --shield and --pairing work."""
    path = tmp_path / "hop.json"
    run(trace_hopping, monkeypatch, "--json", str(path))
    data = json.loads(path.read_text())
    assert set(data["spies"]) == {"one_dongle", "three_dongles", "parked", "wideband"}
    assert data["spies"]["wideband"]["success"]
    run(trace_hopping, monkeypatch, "--pairing", "--shield", "--cancel", "25", "--spy", "one_dongle",
        "--spy", "three_dongles", "--csa", "1", "--channels", "10", "--seed", "4")
    out = capsys.readouterr().out
    for text in ("STEP 1", "STEP 2", "STEP 3", "STEP 4", "Public Key", "the shield is on"):
        assert text in out


def test_test_real_heart_runs_on_the_fitbit_summary(monkeypatch, capsys, tmp_path):
    """python test_real_heart.py --daily examples/real_heart_daily_fitbit.csv prints every step and saves JSON."""
    from pathlib import Path
    daily = Path(__file__).resolve().parents[2] / "examples" / "real_heart_daily_fitbit.csv"
    path = tmp_path / "real.json"
    copy = tmp_path / "copy.csv"
    run(test_real_heart, monkeypatch, "--daily", str(daily), "--baseline", "14", "--min-test-days", "10",
        "--save-daily", str(copy), "--json", str(path))
    data = json.loads(path.read_text())
    assert data["people"] == 13 and copy.read_text() == daily.read_text()
    out = capsys.readouterr().out
    for text in ("STEP 1", "STEP 2", "STEP 3", "STEP 4", "false alarms per person-year"):
        assert text in out


def test_test_real_heart_reads_raw_fitbit_files(monkeypatch, capsys, tmp_path):
    """--fitbit reads raw heartrate_seconds_merged.csv files."""
    lines = ["Id,Time,Value"]
    for person in ("1", "2"):
        for day in range(1, 31):
            for minute in range(0, 700):
                if minute % 7 == 0:
                    lines.append(f"{person},4/{day}/2016 {1 + minute // 60 % 12}:{minute % 60:02d}:00 "
                                 f"{'AM' if minute < 660 else 'PM'},{60 + day % 3}")
    raw = tmp_path / "hr.csv"
    raw.write_text("\n".join(lines) + "\n")
    run(test_real_heart, monkeypatch, "--fitbit", str(raw), "--baseline", "10", "--min-test-days", "5",
        "--min-minutes", "90")
    assert "2 people" in capsys.readouterr().out
