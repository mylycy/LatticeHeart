"""Tests for the physical radio model of the shield (devices/radio.py)."""
import math
import random

import pytest

from latticeheart.core.protocol import PDU
from latticeheart.devices.radio import (
    RadioSetup,
    RadioShield,
    guardian_self_cancel_needed_db,
    mean_levels,
    packet_capture_percent,
    path_loss_db,
    power_sum_dbm,
    spy_distances,
)
from latticeheart.experiments.scenarios import scenario_f_physical_radio


def pdu(sender: str = "Implant") -> PDU:
    """A small implant packet to feed the shield."""
    return PDU("pairing", "Public Key", sender, bytes(64), True)


def test_path_loss_grows_with_distance_and_has_a_floor():
    """40 dB at 1 m, +25 dB per decade with exponent 2.5, and no gain below 10 cm."""
    assert path_loss_db(1.0, 2.5) == pytest.approx(40.0)
    assert path_loss_db(10.0, 2.5) == pytest.approx(65.0)
    assert path_loss_db(0.01, 2.0) == path_loss_db(0.1, 2.0)


def test_power_sum_adds_powers_not_decibels():
    """Two equal signals add up to 3 dB more, not double the dB."""
    assert power_sum_dbm(-50.0, -50.0) == pytest.approx(-50.0 + 10 * math.log10(2))


def test_spy_on_far_side_is_farther_from_guardian():
    """At 180 degrees the spy is 0.3 m farther from the Guardian than from the implant."""
    d_implant, d_guardian = spy_distances(RadioSetup(spy_distance_m=3.0, spy_angle_deg=180.0))
    assert d_implant == 3.0 and d_guardian == pytest.approx(3.3)
    _, d_near = spy_distances(RadioSetup(spy_distance_m=3.0, spy_angle_deg=0.0))
    assert d_near == pytest.approx(2.7)


def test_mean_levels_and_cancellation():
    """MIMO cancellation raises the SINR by about its value when jamming dominates."""
    plain = mean_levels(RadioSetup())
    mimo = mean_levels(RadioSetup(spy_cancellation_db=10.0))
    assert plain["snr_without_shield_db"] > 20
    assert mimo["sinr_with_shield_db"] - plain["sinr_with_shield_db"] == pytest.approx(10.0, abs=0.2)


def test_guardian_self_cancel_grows_with_jam_power():
    """Every extra dB of jamming is one more dB the Guardian must cancel."""
    low = guardian_self_cancel_needed_db(RadioSetup(jam_dbm=0.0))
    high = guardian_self_cancel_needed_db(RadioSetup(jam_dbm=10.0))
    assert high - low == pytest.approx(10.0)


def test_radio_shield_only_acts_on_the_implant_while_on():
    """Off, or for the Guardian's own packets, the shield never blocks and logs nothing."""
    shield = RadioShield("Implant", RadioSetup(jam_dbm=30.0), random.Random(0))
    assert not shield.blocks(pdu())
    shield.on()
    assert not shield.blocks(pdu("Guardian"))
    assert shield.decisions == []
    assert shield.blocks(pdu())  # strong jamming, ordinary receiver
    assert shield.decisions[0]["recorded"] is False


def test_without_fading_the_decision_is_deterministic():
    """No shadowing, no Rayleigh: the SINR is exactly the average one."""
    setup = RadioSetup(shadowing_sigma_db=0.0, rayleigh=False, spy_cancellation_db=40.0)
    shield = RadioShield("Implant", setup, random.Random(0))
    shield.on()
    assert shield.spy_sinr_db() == pytest.approx(mean_levels(setup)["sinr_with_shield_db"], abs=0.05)
    assert packet_capture_percent(setup, packets=50) == 100.0


def test_capture_drops_with_more_jamming():
    """More jam power, fewer packets recorded."""
    weak = packet_capture_percent(RadioSetup(jam_dbm=-20.0, spy_cancellation_db=25.0), packets=3000)
    strong = packet_capture_percent(RadioSetup(jam_dbm=10.0, spy_cancellation_db=25.0), packets=3000)
    assert weak > strong


def test_scenario_f_shapes_and_mimo_beats_ordinary():
    """One row per jam x distance per receiver; the MIMO spy never does worse."""
    f = scenario_f_physical_radio(distances=(3.0,), jam_levels=(-10.0,), body_losses=(25.0,), trials=20, nights=2)
    ordinary, mimo = f["receivers"]
    assert len(ordinary["rows"]) == 1 and len(f["body_loss"]) == 2
    assert mimo["rows"][0]["pairings_broken_percent"] >= ordinary["rows"][0]["pairings_broken_percent"]
    assert f["no_shield"][0]["packets_recorded_percent"] > 90
