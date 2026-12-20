"""Tests for the synthetic telemetry."""
from latticeheart.telemetry import DailyTelemetry, Episode, EpisodeType, TelemetryGenerator


def test_round_trip_through_bytes():
    original = DailyTelemetry(42, 97.53, 70, 58, 120, 30, 50, 520,
                              [Episode(EpisodeType.ATRIAL_FIBRILLATION, 600, 150)])
    assert DailyTelemetry.from_bytes(original.to_bytes()) == original


def test_same_seed_gives_same_patient():
    assert TelemetryGenerator(7).day(1) == TelemetryGenerator(7).day(1)


def test_values_stay_in_plausible_ranges():
    generator = TelemetryGenerator(1)
    for day in range(1, 3651):
        reading = generator.day(day)
        assert 0 <= reading.battery_percent <= 100
        assert 30 <= reading.heart_rate_min_bpm <= reading.heart_rate_avg_bpm <= reading.heart_rate_max_bpm <= 220
        assert 0 <= reading.pacing_percent <= 100


def test_raising_lower_rate_makes_pacemaker_take_over():
    normal = TelemetryGenerator(2).day(10, lower_rate_bpm=50)
    raised = TelemetryGenerator(2).day(10, lower_rate_bpm=95)
    assert raised.heart_rate_min_bpm == 95
    assert raised.pacing_percent > normal.pacing_percent


def test_extra_drain_lowers_battery():
    assert TelemetryGenerator(2).day(10, extra_drain_percent=5).battery_percent < \
        TelemetryGenerator(2).day(10).battery_percent - 4
