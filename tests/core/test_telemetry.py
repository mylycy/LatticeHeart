"""Tests for the synthetic telemetry."""
from latticeheart.core.telemetry import DailyTelemetry, Episode, EpisodeType, TelemetryGenerator


def test_round_trip_through_bytes():
    """Packing to bytes and reading back gives the same reading."""
    original = DailyTelemetry(42, 97.53, 70, 58, 120, 30, 50, 520,
                              [Episode(EpisodeType.ATRIAL_FIBRILLATION, 600, 150)])
    assert DailyTelemetry.from_bytes(original.to_bytes()) == original


def test_same_seed_gives_same_patient():
    """A seed always produces the same simulated patient."""
    assert TelemetryGenerator(7).day(1) == TelemetryGenerator(7).day(1)


def test_values_stay_in_plausible_ranges():
    """Ten years of readings stay within believable limits."""
    generator = TelemetryGenerator(1)
    for day in range(1, 3651):
        reading = generator.day(day)
        assert 0 <= reading.battery_percent <= 100
        assert 30 <= reading.heart_rate_min_bpm <= reading.heart_rate_avg_bpm <= reading.heart_rate_max_bpm <= 220
        assert 0 <= reading.pacing_percent <= 100


def test_raising_lower_rate_makes_pacemaker_take_over():
    """A lower rate above the patient's rhythm forces near-constant pacing."""
    normal = TelemetryGenerator(2).day(10, lower_rate_bpm=50)
    raised = TelemetryGenerator(2).day(10, lower_rate_bpm=95)
    assert raised.heart_rate_min_bpm == 95
    assert raised.pacing_percent > normal.pacing_percent


def test_extra_drain_lowers_battery():
    """Battery lost to extra connections shows in the reading."""
    assert TelemetryGenerator(2).day(10, extra_drain_percent=5).battery_percent < \
        TelemetryGenerator(2).day(10).battery_percent - 4


def test_heart_rate_order_holds_even_with_a_very_high_lower_rate():
    """min <= avg <= max for every patient, even after a malicious 100 bpm setting (review fix)."""
    for seed in range(100):
        generator = TelemetryGenerator(seed)
        for day in range(1, 20):
            r = generator.day(day, lower_rate_bpm=100)
            assert r.heart_rate_min_bpm <= r.heart_rate_avg_bpm <= r.heart_rate_max_bpm


def test_to_dict_uses_episode_names():
    """Episodes are shown by name (easy to read in JSON), not by number."""
    reading = DailyTelemetry(1, 99.0, 70, 60, 110, 20, 50, 500,
                             [Episode(EpisodeType.VENTRICULAR_TACHYCARDIA, 30, 190)])
    assert reading.to_dict()["episodes"][0]["type"] == "VENTRICULAR_TACHYCARDIA"


def test_binary_size_is_12_bytes_plus_6_per_episode():
    """The packed reading stays small: a 12-byte header and 6 bytes per episode."""
    empty = DailyTelemetry(1, 99.0, 70, 60, 110, 20, 50, 500)
    two = DailyTelemetry(1, 99.0, 70, 60, 110, 20, 50, 500,
                         [Episode(EpisodeType.ATRIAL_FIBRILLATION, 1, 150)] * 2)
    assert len(empty.to_bytes()) == 12 and len(two.to_bytes()) == 24


def test_battery_goes_down_over_the_years():
    """Battery falls from ~100% to near 0% over the 10-year life."""
    generator = TelemetryGenerator(5)
    assert generator.day(1).battery_percent > 99
    assert TelemetryGenerator(5).day(10 * 365).battery_percent < 1
