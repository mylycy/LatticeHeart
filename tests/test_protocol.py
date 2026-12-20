"""Tests for the pairing model and the recording attacker."""
from latticeheart.protocol import (
    AUTHREQ_SECURE_CONNECTIONS,
    QuantumOracle,
    Transcript,
    attacker_decrypt_session,
    attacker_recover_ltk,
    encrypted_session,
    pair_with_ecdh,
    pair_with_ml_kem,
)


def test_pairing_request_sets_secure_connections_bit():
    transcript = Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant")
    for name in ("Pairing Request", "Pairing Response"):
        auth_req = transcript.find(name).payload[3]
        assert auth_req & AUTHREQ_SECURE_CONNECTIONS, f"{name} must request Secure Connections"


def test_pairing_request_comes_from_central():
    transcript = Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant")
    assert transcript.find("Pairing Request").sender == "Reader"


def test_ecdh_public_keys_are_64_bytes_in_the_clear():
    transcript = Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant")
    for sender in ("Reader", "Implant"):
        pdu = transcript.find("Public Key", sender)
        assert pdu.size_bytes == 64 and pdu.in_the_clear


def test_attacker_with_quantum_oracle_rebuilds_ltk_and_reads_data():
    oracle, transcript = QuantumOracle(), Transcript()
    ltk = pair_with_ecdh(transcript, "Reader", "Implant", oracle)
    encrypted_session(transcript, 1, "Reader", "Implant", ltk, b"secret telemetry")
    recovered = attacker_recover_ltk(transcript, oracle, "Reader", "Implant")
    assert recovered == ltk
    assert attacker_decrypt_session(transcript, 1, recovered, "Reader", "Implant") == b"secret telemetry"


def test_attacker_without_implant_public_key_fails():
    """Basis for Scenario D: if one public key is never recorded, the key cannot be rebuilt."""
    oracle, transcript = QuantumOracle(), Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant", oracle)
    transcript.pdus = [p for p in transcript.pdus if not (p.name == "Public Key" and p.sender == "Implant")]
    assert attacker_recover_ltk(transcript, oracle, "Reader", "Implant") is None


def test_attacker_cannot_break_ml_kem():
    oracle, transcript = QuantumOracle(), Transcript()
    pair_with_ml_kem(transcript, "Hospital", "Guardian")
    assert attacker_recover_ltk(transcript, oracle, "Hospital", "Guardian") is None
