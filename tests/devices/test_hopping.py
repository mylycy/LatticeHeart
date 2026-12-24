"""Tests for BLE frequency hopping and the four spy models."""
import random

import pytest

from latticeheart.devices.air import Shield
from latticeheart.devices.hopping import (
    AirPacket, Connection, csa1_channel, csa2_channel, follow_delay_ms, jam_power_saving_db, night_packets,
    pairing_packets, schedule, spy_on_connection,
)

SAMPLE_AA = 0x8E89BED6  # Access Address of the sample data in the Bluetooth Core Specification


def test_csa2_matches_the_specification_sample_data():
    """CSA #2 gives the channels listed in the Bluetooth specification's sample data."""
    assert [csa2_channel(k, SAMPLE_AA, list(range(37))) for k in range(4)] == [25, 20, 6, 21]
    nine = [9, 10, 21, 22, 23, 33, 34, 35, 36]
    assert [csa2_channel(k, SAMPLE_AA, nine) for k in range(4)] == [35, 9, 33, 21]


def test_csa1_adds_the_hop_and_remaps_unused_channels():
    """CSA #1 adds the hop increment; a channel not in the map is moved onto a used one."""
    assert csa1_channel(0, 7, list(range(37))) == (7, 7)
    assert csa1_channel(0, 7, [1, 2, 3]) == (2, 7)   # 7 is not used: index 7 % 3 = 1 -> channel 2


def test_connection_stays_on_its_used_channels():
    """Every event uses a channel from the map, with both algorithms."""
    rng = random.Random(1)
    for csa in (1, 2):
        conn = Connection.random(rng, channels=10, csa=csa)
        assert set(conn.channels(200)) <= set(conn.used)
    with pytest.raises(ValueError):
        Connection.random(rng, channels=1)
    with pytest.raises(ValueError):
        Connection.random(rng, csa=3)


def test_schedule_puts_guardian_then_implant_in_one_event():
    """The Guardian speaks first in an event and the implant answers in the same event."""
    timeline = schedule([AirPacket("a", "Guardian", False), AirPacket("b", "Implant", False),
                         AirPacket("c", "Implant", False)])
    assert [(e, p.name) for e, p in timeline] == [(2, "a"), (2, "b"), (3, "c")]


def test_pairing_needs_both_keys_and_both_randoms():
    """The recorder needs 8 pairing packets: 3+3 public key pieces and 2 random values."""
    assert sum(p.needed for p in pairing_packets()) == 8
    night = night_packets(4)
    assert sum(p.needed for p in night) == 2 and sum(p.data for p in night) == 4


def test_three_sniffers_and_wideband_record_everything():
    """Spies that catch the start, or hear every channel, get the whole connection."""
    conn = Connection.random(random.Random(2))
    for model in ("three_dongles", "wideband"):
        result = spy_on_connection(conn, pairing_packets(), model, random.Random(3))
        assert result.success and not result.missed


def test_parked_radio_misses_most_packets():
    """A radio that never moves hears only the events on its own channel."""
    conn = Connection.random(random.Random(4))
    result = spy_on_connection(conn, pairing_packets(), "parked", random.Random(5))
    assert not result.success and result.following_from_event is None


def test_one_sniffer_either_follows_from_the_start_or_starts_late():
    """Over many connections, a single sniffer catches the start about 1 time in 3."""
    rng = random.Random(6)
    caught = 0
    for _ in range(600):
        conn = Connection.random(rng)
        result = spy_on_connection(conn, pairing_packets() * 20, "one_dongle", rng)
        caught += result.caught_connect_ind
        if not result.caught_connect_ind:
            assert result.following_from_event is None or result.following_from_event > 2
    assert 150 < caught < 250


def test_shield_jams_implant_packets_only():
    """With a perfect shield the spy loses every implant packet but still hears the Guardian."""
    conn = Connection.random(random.Random(7))
    shield = Shield("Implant", 1.0, random.Random(8))
    shield.on()
    result = spy_on_connection(conn, night_packets(), "wideband", random.Random(9), shield)
    assert result.jammed == ["LL_ENC_RSP"] and "LL_ENC_REQ" in result.recorded
    assert result.data_recorded == 0 and not result.success


def test_unknown_spy_model_is_refused():
    """A typo in the spy model is an error, not a silent default."""
    with pytest.raises(ValueError):
        spy_on_connection(Connection.random(random.Random(1)), night_packets(), "satellite", random.Random(1))


def test_power_saving_and_follow_delay():
    """One channel of 37 is 15.7 dB; a lone sniffer needs seconds to start following."""
    assert jam_power_saving_db(37) == 15.7 and jam_power_saving_db(1) == 0.0
    delay = follow_delay_ms(Connection.random(random.Random(10)), random.Random(11))
    assert delay is not None and delay > 100
    assert follow_delay_ms(Connection.random(random.Random(10)), random.Random(11), events=1) is None
