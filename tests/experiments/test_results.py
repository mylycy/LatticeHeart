"""Tests for the Phase 6 final table."""
from latticeheart.experiments.results import ACTIVE_ATTACKS, LAYERS, attack_success, build_final_table


def test_final_table_has_every_row_and_layer():
    """Every attack row has a cell for each protection layer plus "works"."""
    result = build_final_table(shield_effectiveness=0.9, patients=6, days=120, trials=50)
    table = result["table"]
    assert set(table) == {"passive_recorder_nights_read", "recorded_phone_uploads_opened", *ACTIVE_ATTACKS}
    for cells in table.values():
        assert set(cells) == {"works", *LAYERS}


def test_only_the_ai_layer_sees_active_attacks():
    """No Guardian, crypto and shield never watch for attacks; only the AI layer does."""
    table = build_final_table(patients=6, days=120, trials=20)["table"]
    for label in ACTIVE_ATTACKS:
        assert table[label]["no_guardian"] == table[label]["plus_shield"] == "not seen"
        assert table[label]["plus_ai"].startswith("seen")


def test_shield_changes_only_the_radio_row():
    """A perfect shield hides the radio; the hospital leg is protected either way."""
    perfect = build_final_table(shield_effectiveness=1.0, patients=6, days=120, trials=20)
    assert perfect["table"]["passive_recorder_nights_read"]["plus_shield"].startswith("0% of nights read")
    assert perfect["table"]["passive_recorder_nights_read"]["crypto_only"].startswith("100% of nights read")
    assert perfect["raw"]["sealed_packets"]["opened"] == 0


def test_attack_success_handles_missing_labels():
    """A label with no days gives None instead of a crash."""
    rows = [{"label": "replay", "attack_applied": 0}, {"label": "replay", "attack_applied": 1}]
    success = attack_success(rows)
    assert success["replay"] == 50.0 and success["fake_pairing"] is None
