"""
scenarios.py
============
The research scenarios, built from the pieces in protocol.py.

Nothing here prints: each scenario runs and returns its results as data.
report.py does the printing.

  A - today: implant talks ECDH directly with a reader/app.
  B - Guardian: implant <-> Guardian unchanged (ECDH); Guardian <-> hospital
      upgraded to ML-KEM.
  C - years under the same key: one pairing, then a telemetry read every
      night for years, all protected by the same LTK.
  D - Guardian with radio shield: how often can the recorder still break
      the pairing and read nights, for different shield effectiveness?
  E - where the spy stands: Scenario D again with three spy models, to see
      how much depends on the spy's packet losses being spread out or grouped.
  F - physical radio: the shield's losses come from power, distance and
      fading (devices/radio.py) instead of a guessed effectiveness.
  G - frequency hopping: four kinds of spy try to follow the BLE channel
      jumps (devices/hopping.py), with and without the shield.

guardian_full_night() runs the whole Guardian flow with device objects
(implant, Guardian, phone, hospital) and is used by trace_guardian_night.py.
"""
import random

from latticeheart.core import crypto
from latticeheart.attacks.quantum_attacker import QuantumAttacker
from latticeheart.devices import Air, Guardian, Hospital, Implant, Phone, Shield
from latticeheart.devices.air import SPY_MODELS
from latticeheart.devices.hopping import (
    SPY_MODELS as HOPPING_SPIES, Connection, follow_delay_ms, jam_power_saving_db, night_packets,
    pairing_packets, spy_on_connection,
)
from latticeheart.devices.radio import (
    RadioSetup,
    RadioShield,
    guardian_self_cancel_needed_db,
    mean_levels,
    packet_capture_percent,
)
from latticeheart.core.protocol import (
    QuantumOracle,
    Transcript,
    decrypt_session,
    attacker_recover_ltk,
    encrypted_session,
    pair_with_ecdh,
    pair_with_ml_kem,
)
from latticeheart.core.telemetry import DailyTelemetry, TelemetryGenerator

IMPLANT = "Implant"
READER = "Reader/App"
GUARDIAN = "Guardian"
HOSPITAL = "Hospital"


def _try_to_read(transcript: Transcript, oracle: QuantumOracle, central: str, peripheral: str) -> dict:
    """Plays the future quantum attacker against one recorded link."""
    ltk = attacker_recover_ltk(transcript, oracle, central, peripheral)
    if ltk is None:
        return {"ltk_recovered": False, "readings": []}
    readings = [DailyTelemetry.from_bytes(decrypt_session(transcript, s, ltk, central, peripheral))
                for s in transcript.sessions]
    return {"ltk_recovered": True, "readings": readings}


def scenario_a_today(seed: int | None = None) -> dict:
    """The implant pairs with a reader/app using ECDH, then sends one telemetry reading."""
    oracle = QuantumOracle()
    transcript = Transcript()
    reading = TelemetryGenerator(seed).day(1)

    ltk = pair_with_ecdh(transcript, READER, IMPLANT, oracle)
    encrypted_session(transcript, 1, READER, IMPLANT, ltk, reading.to_bytes())

    attack = _try_to_read(transcript, oracle, READER, IMPLANT)
    return {
        "name": "Scenario A - today",
        "transcript": transcript,
        "sent": reading,
        "attack": attack,
    }


def scenario_b_guardian(seed: int | None = None) -> dict:
    """
    The Guardian reads the implant (ECDH, nothing changes on the implant)
    and forwards the reading to the hospital over an ML-KEM link.
    """
    oracle = QuantumOracle()
    reading = TelemetryGenerator(seed).day(1)

    inner = Transcript()
    inner_ltk = pair_with_ecdh(inner, GUARDIAN, IMPLANT, oracle)
    encrypted_session(inner, 1, GUARDIAN, IMPLANT, inner_ltk, reading.to_bytes())

    outer = Transcript()
    outer_ltk = pair_with_ml_kem(outer, HOSPITAL, GUARDIAN)
    encrypted_session(outer, 1, HOSPITAL, GUARDIAN, outer_ltk, reading.to_bytes())

    return {
        "name": "Scenario B - Guardian",
        "sent": reading,
        "inner_leg": {"transcript": inner, "attack": _try_to_read(inner, oracle, GUARDIAN, IMPLANT)},
        "outer_leg": {"transcript": outer, "attack": _try_to_read(outer, oracle, HOSPITAL, GUARDIAN)},
    }


def scenario_c_years_same_key(years: int = 10, checkpoints: tuple[int, ...] = (1, 5, 10),
                              seed: int | None = None) -> dict:
    """
    One pairing, then one telemetry read per night for `years` years, all
    under the same LTK. The attacker records everything and, once a quantum
    computer exists, breaks the single pairing to read every night at once.

    Returns how much is exposed after each checkpoint year.
    """
    oracle = QuantumOracle()
    transcript = Transcript()
    generator = TelemetryGenerator(seed)

    ltk = pair_with_ecdh(transcript, READER, IMPLANT, oracle)
    days = years * 365
    for day in range(1, days + 1):
        encrypted_session(transcript, day, READER, IMPLANT, ltk, generator.day(day).to_bytes())

    attack = _try_to_read(transcript, oracle, READER, IMPLANT)
    readings = attack["readings"]

    rows = []
    for year in checkpoints:
        if year > years:
            continue
        exposed = [r for r in readings if r.day <= year * 365]
        session_bytes = sum(p.size_bytes for p in transcript.pdus if 0 < p.session <= year * 365)
        rows.append({
            "year": year,
            "readings_exposed": len(exposed),
            "episodes_exposed": sum(len(r.episodes) for r in exposed),
            "bytes_recorded": session_bytes,
            "pairings_to_break": 1,
        })

    return {
        "name": "Scenario C - years under the same key",
        "transcript": transcript,
        "days": days,
        "ltk_recovered": attack["ltk_recovered"],
        "rows": rows,
    }


# --- Scenarios with real device objects (latticeheart/devices) -----------------------

def guardian_full_night(seed: int | None = 7, days: int = 3, shield_effectiveness: float = 0.9,
                        shield_seed: int | None = 1, spy: str = "independent") -> dict:
    """
    The whole Guardian flow, used by trace_guardian_night.py:
    clinic pairing with the shield, then `days` nights of
    shield on -> read -> shield off -> seal -> phone carries -> hospital opens,
    and finally the quantum attacker on everything it recorded.
    """
    oracle = QuantumOracle()
    air = Air()
    implant = Implant(seed=seed)
    hospital = Hospital()
    phone = Phone()
    shield = Shield(protects=implant.name, effectiveness=shield_effectiveness, rng=random.Random(shield_seed), spy=spy)
    guardian = Guardian(hospital.encapsulation_key, shield)

    guardian.pair_with_implant(air, implant, oracle)
    for day in range(1, days + 1):
        phone.carry(guardian.nightly_exchange(air, implant, day))
    received = phone.upload_to(hospital)

    expected = TelemetryGenerator(seed)  # same patient, to check the hospital got the real data
    sent = [expected.day(day) for day in range(1, days + 1)]

    attacker = QuantumAttacker(oracle)
    report = attacker.attack_radio(air.recorded, guardian.name, implant.name)
    attacker.attack_sealed_packets(phone.uploaded, report)

    return {
        "name": "Guardian - full night flow",
        "air": air,
        "guardian_log": guardian.log,
        "sent": sent,
        "hospital_received": received,
        "sealed_sizes": [len(p) for p in phone.uploaded],
        "attack": report,
        "shield_effectiveness": shield_effectiveness,
        "spy": spy,
    }


def _shield_trials(make_shield, trials: int, nights: int, rng: random.Random) -> dict:
    """
    Repeats `trials` times: pair the Guardian with a fresh implant (shield on),
    run `nights` nightly reads, then let the quantum attacker work on what its
    antenna recorded. `make_shield(implant_name)` builds each patient's shield.
    """
    hospital_key, _ = _hospital_keys()
    broken = nights_read = 0
    for _ in range(trials):
        oracle, air, implant = QuantumOracle(), Air(), Implant(seed=rng.randrange(1 << 30))
        guardian = Guardian(hospital_key, make_shield(implant.name))
        guardian.pair_with_implant(air, implant, oracle)
        for day in range(1, nights + 1):
            guardian.nightly_exchange(air, implant, day, seal=False)
        report = QuantumAttacker(oracle).attack_radio(air.recorded, guardian.name, implant.name)
        broken += report.ltk_recovered
        nights_read += report.nights_read
    return {"pairings_broken_percent": round(100 * broken / trials, 1),
            "nights_read_percent": round(100 * nights_read / (trials * nights), 1)}


def scenario_d_shield(levels: tuple[float, ...] = (0.0, 0.5, 0.75, 0.9, 0.99), trials: int = 1000,
                      nights: int = 10, seed: int = 1, spy: str = "independent") -> dict:
    """
    Scenario D: does the shield stop the recorder?

    For each shield effectiveness, we repeat `trials` times: pair the Guardian
    with the implant (shield on), run `nights` nightly reads, then let the
    quantum attacker work on what its antenna recorded. 0.0 = no shield.

    To rebuild the LTK the attacker needs the implant's public key AND its
    Pairing Random. To read one night it also needs that night's LL_ENC_RSP
    and Data packets, all sent by the implant, so all of them can be jammed.

    `spy` is how the spy's luck is spread (see devices/air.py). The default,
    "independent", is the original (optimistic) model.
    """
    rng = random.Random(seed)
    rows = []
    for level in levels:
        rows.append({"shield_effectiveness": level,
                     **_shield_trials(lambda name: Shield(name, level, rng, spy=spy), trials, nights, rng)})
    return {"name": "Scenario D - Guardian with radio shield", "trials": trials, "nights": nights, "spy": spy,
            "rows": rows}


def scenario_e_spy_position(levels: tuple[float, ...] = (0.5, 0.9, 0.99), trials: int = 1000,
                            nights: int = 10, seed: int = 1) -> dict:
    """
    Scenario E: the same shield against spies with different luck.

    Runs Scenario D once per spy model (independent, per_exchange,
    fixed_position). On average every spy loses the same share of packets;
    only how the losses are grouped changes. Shows how much of Scenario D's
    good result came from the optimistic "independent" assumption.
    """
    by_spy = {spy: scenario_d_shield(levels, trials, nights, seed, spy)["rows"] for spy in SPY_MODELS}
    rows = []
    for i, level in enumerate(levels):
        rows.append({"shield_effectiveness": level,
                     **{spy: {k: by_spy[spy][i][k] for k in ("pairings_broken_percent", "nights_read_percent")}
                        for spy in SPY_MODELS}})
    return {"name": "Scenario E - where the spy stands", "trials": trials, "nights": nights,
            "spies": list(SPY_MODELS), "rows": rows}


SPY_RECEIVERS = (
    ("ordinary receiver", 0.0),
    ("MIMO receiver, cancels 25 dB", 25.0),
)


def scenario_f_physical_radio(distances: tuple[float, ...] = (1.0, 3.0, 10.0, 30.0),
                              jam_levels: tuple[float, ...] = (-10.0, 0.0, 10.0),
                              body_losses: tuple[float, ...] = (10.0, 25.0, 35.0),
                              base: RadioSetup | None = None, trials: int = 300, nights: int = 10,
                              seed: int = 1) -> dict:
    """
    Scenario F: the shield with a physical radio model instead of a guess.

    For each spy receiver (ordinary, MIMO), each jam power and each distance,
    runs `trials` patients like Scenario D. The spy always stands in its best
    spot (on the side of the implant away from the Guardian) with a 10 dB
    directional antenna. A "no shield" row shows how far the spy can hear the
    implant at all. Also reports how much self-interference cancellation the
    Guardian needs to still hear the implant through its own noise, and
    repeats the default case (3 m, jam 0 dBm) for several body losses.
    """
    base = base or RadioSetup(spy_antenna_gain_db=10.0)
    rng = random.Random(seed)
    no_shield = []
    for d in distances:
        setup = base.with_(spy_distance_m=d, jam_dbm=-300.0)
        no_shield.append({"distance_m": d, "snr_db": mean_levels(setup)["snr_without_shield_db"],
                          "packets_recorded_percent": packet_capture_percent(setup, seed=seed)})
    receivers = []
    for label, cancel in SPY_RECEIVERS:
        rows = []
        for jam in jam_levels:
            for d in distances:
                setup = base.with_(spy_distance_m=d, jam_dbm=jam, spy_cancellation_db=cancel)
                rows.append({
                    "jam_dbm": jam, "distance_m": d,
                    "sinr_db": mean_levels(setup)["sinr_with_shield_db"],
                    "packets_recorded_percent": packet_capture_percent(setup, seed=seed),
                    **_shield_trials(lambda name, st=setup: RadioShield(name, st, rng), trials, nights, rng),
                })
        receivers.append({"receiver": label, "cancellation_db": cancel, "rows": rows})
    self_cancel = [{"jam_dbm": jam, "needed_db": guardian_self_cancel_needed_db(base.with_(jam_dbm=jam))}
                   for jam in jam_levels]
    body = []  # the most uncertain number: how much the chest weakens the implant's signal
    for loss in body_losses:
        for label, cancel in SPY_RECEIVERS:
            setup = base.with_(body_loss_db=loss, spy_cancellation_db=cancel)
            body.append({"body_loss_db": loss, "receiver": label,
                         "sinr_db": mean_levels(setup)["sinr_with_shield_db"],
                         "packets_recorded_percent": packet_capture_percent(setup, seed=seed),
                         "guardian_self_cancel_needed_db": guardian_self_cancel_needed_db(setup),
                         **_shield_trials(lambda name, st=setup: RadioShield(name, st, rng), trials, nights, rng)})
    return {"name": "Scenario F - shield with a physical radio model", "trials": trials, "nights": nights,
            "setup": base, "no_shield": no_shield, "receivers": receivers, "guardian_self_cancel": self_cancel,
            "body_loss": body}


def scenario_g_hopping(spies: tuple[str, ...] = HOPPING_SPIES, channel_counts: tuple[int, ...] = (37, 10),
                       trials: int = 1000, nights: int = 10, csa: int = 2, seed: int = 1,
                       shield_setup: RadioSetup | None = None) -> dict:
    """
    Scenario G: BLE frequency hopping against four kinds of spy.

    Each trial is one patient: a clinic pairing, then `nights` nightly reads,
    each a new connection with new random hop parameters. For each spy model
    and channel map size (37 = all channels; 10 = many channels blocked by
    Wi-Fi), it counts pairings broken (both public keys and both random
    values recorded), nights recorded (LL_ENC_REQ/RSP and at least one telemetry packet) and
    nights readable later (pairing broken AND night recorded). Run once with
    no shield and once with the Guardian jamming only the current channel
    (default: the Scenario F MIMO spy, jam 0 dBm, 3 m).
    Also reports how long a one-dongle spy needs to start following.
    """
    shield_setup = shield_setup or RadioSetup(spy_antenna_gain_db=10.0, spy_cancellation_db=25.0)
    rng = random.Random(seed)
    rows = []
    for shield_on in (False, True):
        for channels in channel_counts:
            for model in spies:
                broken = nights_recorded = readable = 0
                for _ in range(trials):
                    shield = RadioShield("Implant", shield_setup, rng) if shield_on else None

                    def run(packets, session):
                        """One connection past the spy, with the shield on for its duration."""
                        if shield:
                            shield.on()
                        conn = Connection.random(rng, channels, csa)
                        return spy_on_connection(conn, packets, model, rng, shield, session).success

                    pairing_ok = run(pairing_packets(), 0)
                    broken += pairing_ok
                    for night in range(1, nights + 1):
                        got = run(night_packets(), night)
                        nights_recorded += got
                        readable += got and pairing_ok
                total_nights = trials * nights
                rows.append({"shield": shield_on, "channels": channels, "spy": model,
                             "pairings_broken_percent": round(100 * broken / trials, 1),
                             "nights_recorded_percent": round(100 * nights_recorded / total_nights, 1),
                             "nights_readable_later_percent": round(100 * readable / total_nights, 1)})
    delays = sorted(d for d in (follow_delay_ms(Connection.random(rng, 37, csa), rng) for _ in range(trials))
                    if d is not None)
    return {"name": "Scenario G - frequency hopping", "trials": trials, "nights": nights, "csa": csa,
            "shield_setup": shield_setup, "rows": rows,
            "one_dongle_follow_delay_ms": {"median": delays[len(delays) // 2], "p90": delays[int(len(delays) * 0.9)]},
            "jam_power_saving_db": {c: jam_power_saving_db(c) for c in channel_counts}}


_HOSPITAL_KEYS: list = []


def _hospital_keys() -> tuple[bytes, bytes]:
    """One hospital ML-KEM key pair reused across Scenario D trials (the hospital does not change)."""
    if not _HOSPITAL_KEYS:
        _HOSPITAL_KEYS.append(crypto.ml_kem_768_keygen())
    return _HOSPITAL_KEYS[0]
