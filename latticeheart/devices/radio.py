"""
radio.py
========
A simple physical radio model for the shield, to replace the guessed
`effectiveness` number of air.py with numbers we can argue about:
power, distance, fading and the spy's receiver.

The picture (seen from above, distances in metres):

        spy  <-------- d ---------  implant ---- 0.3 m ---- Guardian
                                    (chest)                 (worn, jams)

For every packet the implant sends while the shield is on, the spy's
receiver sees two signals:

  S  the implant's packet:  implant power - body loss - path loss(spy, implant)
  J  the Guardian's noise:  jam power - path loss(spy, Guardian)

and records the packet only if its signal-to-interference-plus-noise ratio
(SINR) is high enough to demodulate BLE:

  SINR = S - (J - spy cancellation) [+] noise floor     (all in dB, [+] = power sum)

Path loss is the usual log-distance model at 2.4 GHz:
  PL(d) = 40 dB + 10 * n * log10(d / 1 m)

Fading has two layers:
  - shadowing: a slow random change in dB (normal, sigma) drawn once per
    exchange for each link (people move, doors close, between nights);
  - Rayleigh fading: a fast random change drawn for every packet.

What this model shows that the old one could not:
  - The implant and the Guardian are close together and far from the spy, so
    distance weakens S and J almost equally. Distance alone does not help the
    spy: what matters is jam power vs implant power, and the spy's tricks.
  - A spy with several antennas (MIMO) can cancel part of the jamming
    (Tippenhauer et al., 2013). `spy_cancellation_db` is that skill.
  - The Guardian must still hear the implant through its own noise, which
    needs self-interference cancellation. `guardian_self_cancel_needed_db()`
    says how much.

ALL NUMBERS ARE ASSUMPTIONS, not measurements. The defaults are typical
textbook values for BLE at 2.4 GHz; the body loss of a signal leaving the
chest is especially uncertain (published values range from about 10 to
over 30 dB depending on depth, angle and frequency).
"""
import math
import random
from dataclasses import dataclass, replace

from latticeheart.core.protocol import PDU
from latticeheart.devices.air import Shield

PATH_LOSS_AT_1M_DB = 40.0  # free space at 2.4 GHz, 1 m


@dataclass(frozen=True)
class RadioSetup:
    """
    Every assumption of the physical model in one place.

    Powers in dBm, losses and gains in dB, distances in metres, angle in degrees.
    spy_angle_deg = 180 puts the spy on the side of the implant away from the
    Guardian (the best spot for the spy: as far as possible from the jammer).
    """
    implant_tx_dbm: float = 0.0
    body_loss_db: float = 25.0
    guardian_offset_m: float = 0.3
    jam_dbm: float = 0.0
    spy_distance_m: float = 3.0
    spy_angle_deg: float = 180.0
    spy_antenna_gain_db: float = 0.0
    spy_noise_floor_dbm: float = -105.0
    spy_required_sinr_db: float = 10.0
    spy_cancellation_db: float = 0.0
    path_loss_exponent: float = 2.5
    shadowing_sigma_db: float = 4.0
    rayleigh: bool = True
    guardian_required_sinr_db: float = 10.0

    def with_(self, **changes) -> "RadioSetup":
        """Returns a copy with some values changed."""
        return replace(self, **changes)


def path_loss_db(distance_m: float, exponent: float) -> float:
    """Log-distance path loss at 2.4 GHz (distances under 10 cm are treated as 10 cm)."""
    return PATH_LOSS_AT_1M_DB + 10 * exponent * math.log10(max(distance_m, 0.1))


def power_sum_dbm(*levels_dbm: float) -> float:
    """Adds powers given in dBm (as powers, not as numbers)."""
    return 10 * math.log10(sum(10 ** (level / 10) for level in levels_dbm))


def spy_distances(setup: RadioSetup) -> tuple[float, float]:
    """Distance from the spy to the implant and to the Guardian."""
    angle = math.radians(setup.spy_angle_deg)
    spy_x, spy_y = setup.spy_distance_m * math.cos(angle), setup.spy_distance_m * math.sin(angle)
    to_guardian = math.hypot(spy_x - setup.guardian_offset_m, spy_y)
    return setup.spy_distance_m, to_guardian


def mean_levels(setup: RadioSetup) -> dict:
    """Average signal levels at the spy, without fading (useful to read the model)."""
    d_implant, d_guardian = spy_distances(setup)
    s = setup.implant_tx_dbm - setup.body_loss_db - path_loss_db(d_implant, setup.path_loss_exponent) \
        + setup.spy_antenna_gain_db
    j = setup.jam_dbm - path_loss_db(d_guardian, setup.path_loss_exponent) + setup.spy_antenna_gain_db
    n = setup.spy_noise_floor_dbm
    return {
        "implant_at_spy_dbm": round(s, 1),
        "jam_at_spy_dbm": round(j, 1),
        "snr_without_shield_db": round(s - n, 1),
        "sinr_with_shield_db": round(s - power_sum_dbm(j - setup.spy_cancellation_db, n), 1),
    }


def guardian_self_cancel_needed_db(setup: RadioSetup) -> float:
    """
    How many dB of its own jamming the Guardian must cancel to still hear the
    implant 0.3 m away. Full-duplex radios have reached about 110 dB in labs
    (Wi-Fi, big hardware); nobody has shown this on a small BLE wearable.
    """
    implant_at_guardian = setup.implant_tx_dbm - setup.body_loss_db \
        - path_loss_db(setup.guardian_offset_m, setup.path_loss_exponent)
    return round(setup.jam_dbm - (implant_at_guardian - setup.guardian_required_sinr_db), 1)


class RadioShield(Shield):
    """
    A Shield whose packet losses come from the physical model above instead
    of a fixed `effectiveness`. It plugs into Air and Guardian like Shield.
    """

    def __init__(self, protects: str, setup: RadioSetup, rng: random.Random):
        """Creates a physical shield for one device's packets."""
        super().__init__(protects, effectiveness=0.0, rng=rng)
        self.setup = setup
        self.spy = "radio"
        self._d_implant, self._d_guardian = spy_distances(setup)
        self._shadow_s = self._shadow_j = 0.0
        self.decisions: list[dict] = []  # one entry per implant packet: what the spy saw

    def on(self) -> None:
        """Turns the shield on and draws this exchange's shadowing for both links."""
        super().on()
        sigma = self.setup.shadowing_sigma_db
        self._shadow_s = self.rng.gauss(0.0, sigma) if sigma else 0.0
        self._shadow_j = self.rng.gauss(0.0, sigma) if sigma else 0.0

    def _fast_fade_db(self) -> float:
        """Rayleigh fading for one packet (power gain in dB, average 1)."""
        if not self.setup.rayleigh:
            return 0.0
        return 10 * math.log10(max(self.rng.expovariate(1.0), 1e-12))

    def spy_sinr_db(self) -> float:
        """Draws the SINR the spy sees for one implant packet in the current exchange."""
        st = self.setup
        s = st.implant_tx_dbm - st.body_loss_db - path_loss_db(self._d_implant, st.path_loss_exponent) \
            + st.spy_antenna_gain_db + self._shadow_s + self._fast_fade_db()
        j = st.jam_dbm - path_loss_db(self._d_guardian, st.path_loss_exponent) \
            + st.spy_antenna_gain_db + self._shadow_j + self._fast_fade_db()
        return s - power_sum_dbm(j - st.spy_cancellation_db, st.spy_noise_floor_dbm)

    def blocks(self, pdu: PDU) -> bool:
        """The spy loses the packet if its SINR is below what BLE needs."""
        if not (self.active and pdu.sender == self.protects):
            return False
        sinr = self.spy_sinr_db()
        recorded = sinr >= self.setup.spy_required_sinr_db
        self.decisions.append({"packet": pdu.name, "session": pdu.session, "sinr_db": round(sinr, 1),
                               "recorded": recorded})
        return not recorded


def packet_capture_percent(setup: RadioSetup, packets: int = 20000, seed: int = 1) -> float:
    """Share of implant packets the spy records with this setup (one packet per exchange, many exchanges)."""
    shield = RadioShield("Implant", setup, random.Random(seed))
    recorded = 0
    for _ in range(packets):
        shield.on()
        recorded += shield.spy_sinr_db() >= setup.spy_required_sinr_db
    return round(100 * recorded / packets, 2)
