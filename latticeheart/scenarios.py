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
"""
from latticeheart.protocol import (
    QuantumOracle,
    Transcript,
    attacker_decrypt_session,
    attacker_recover_ltk,
    encrypted_session,
    pair_with_ecdh,
    pair_with_ml_kem,
)
from latticeheart.telemetry import DailyTelemetry, TelemetryGenerator

IMPLANT = "Implant"
READER = "Reader/App"
GUARDIAN = "Guardian"
HOSPITAL = "Hospital"


def _try_to_read(transcript: Transcript, oracle: QuantumOracle, central: str, peripheral: str) -> dict:
    """Plays the future quantum attacker against one recorded link."""
    ltk = attacker_recover_ltk(transcript, oracle, central, peripheral)
    if ltk is None:
        return {"ltk_recovered": False, "readings": []}
    readings = [DailyTelemetry.from_bytes(attacker_decrypt_session(transcript, s, ltk, central, peripheral))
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
