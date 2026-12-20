"""Tests for the pairing model and the recording attacker."""
import pytest

from latticeheart.core import crypto
from latticeheart.core.protocol import (
    AUTHREQ_SECURE_CONNECTIONS,
    CONNECT_IND_BYTES,
    QuantumOracle,
    Transcript,
    attacker_recover_ltk,
    decrypt_session,
    encrypted_session,
    pair_with_ecdh,
    pair_with_ml_kem,
    connect_request,
    send_command,
    session_key_for,
)


def test_pairing_request_sets_secure_connections_bit():
    """Bit 3 of AuthReq must be on: this is LE Secure Connections (the bug fixed in Phase 3)."""
    transcript = Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant")
    for name in ("Pairing Request", "Pairing Response"):
        auth_req = transcript.find(name).payload[3]
        assert auth_req & AUTHREQ_SECURE_CONNECTIONS, f"{name} must request Secure Connections"


def test_pairing_request_comes_from_central():
    """The reader/Guardian starts pairing, not the implant."""
    transcript = Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant")
    assert transcript.find("Pairing Request").sender == "Reader"


def test_ecdh_public_keys_are_64_bytes_in_the_clear():
    """Both public keys travel unencrypted: this is what a recorder keeps for later."""
    transcript = Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant")
    for sender in ("Reader", "Implant"):
        pdu = transcript.find("Public Key", sender)
        assert pdu.size_bytes == 64 and pdu.in_the_clear


def test_attacker_with_quantum_oracle_rebuilds_ltk_and_reads_data():
    """Harvest now, decrypt later works against ECDH."""
    oracle, transcript = QuantumOracle(), Transcript()
    ltk = pair_with_ecdh(transcript, "Reader", "Implant", oracle)
    encrypted_session(transcript, 1, "Reader", "Implant", ltk, b"secret telemetry")
    recovered = attacker_recover_ltk(transcript, oracle, "Reader", "Implant")
    assert recovered == ltk
    assert decrypt_session(transcript, 1, recovered, "Reader", "Implant") == b"secret telemetry"


def test_attacker_without_implant_public_key_fails():
    """Basis for Scenario D: if one public key is never recorded, the key cannot be rebuilt."""
    oracle, transcript = QuantumOracle(), Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant", oracle)
    transcript.pdus = [p for p in transcript.pdus if not (p.name == "Public Key" and p.sender == "Implant")]
    assert attacker_recover_ltk(transcript, oracle, "Reader", "Implant") is None


def test_attacker_cannot_break_ml_kem():
    """The oracle has nothing to offer against ML-KEM."""
    oracle, transcript = QuantumOracle(), Transcript()
    pair_with_ml_kem(transcript, "Hospital", "Guardian")
    assert attacker_recover_ltk(transcript, oracle, "Hospital", "Guardian") is None


def test_transcript_counts_bytes_and_sessions():
    """Totals add up, and later connections are listed by number."""
    transcript = Transcript()
    ltk = pair_with_ecdh(transcript, "Reader", "Implant")
    encrypted_session(transcript, 1, "Reader", "Implant", ltk, b"a")
    encrypted_session(transcript, 2, "Reader", "Implant", ltk, b"b")
    assert transcript.sessions == [1, 2]
    assert transcript.total_bytes == sum(p.size_bytes for p in transcript.pdus)
    assert 0 < transcript.bytes_in_the_clear < transcript.total_bytes


def test_find_raises_when_packet_is_missing():
    """Looking for a packet that was never sent is an error, not a silent None."""
    with pytest.raises(LookupError):
        Transcript().find("Public Key", "Implant")


def test_ml_kem_pairing_sends_kem_sizes_in_the_clear():
    """The ML-KEM leg sends a 1184-byte key and a 1088-byte ciphertext, both public."""
    transcript = Transcript()
    pair_with_ml_kem(transcript, "Hospital", "Guardian")
    assert transcript.find("Encapsulation Key", "Guardian").size_bytes == 1184
    assert transcript.find("Ciphertext", "Hospital").size_bytes == 1088


def test_wrong_ltk_cannot_decrypt_a_session():
    """A different LTK (for example a wrong guess) fails the integrity check."""
    transcript = Transcript()
    ltk = pair_with_ecdh(transcript, "Reader", "Implant")
    encrypted_session(transcript, 1, "Reader", "Implant", ltk, b"secret")
    with pytest.raises(Exception):
        decrypt_session(transcript, 1, b"\x00" * 16, "Reader", "Implant")


def test_oracle_knows_nothing_about_unregistered_keys():
    """The stand-in for Shor only answers for ECDH keys it has seen."""
    assert QuantumOracle().recover_private_key(b"\x00" * 64) is None


def test_send_command_can_be_read_with_the_session_key():
    """A command is encrypted with the session key that both sides can rebuild."""
    transcript = Transcript()
    ltk = pair_with_ecdh(transcript, "Clinic", "Implant")
    pdu = send_command(transcript, 5, "Clinic", "Implant", ltk, b"\x01\x3c")
    key = session_key_for(transcript, 5, ltk, "Clinic", "Implant")
    nonce = pdu.payload[:crypto.AES_CCM_NONCE_BYTES]
    assert crypto.decrypt_aes_ccm(key, nonce, pdu.payload[crypto.AES_CCM_NONCE_BYTES:]) == b"\x01\x3c"
    assert not pdu.in_the_clear


def test_connect_request_is_34_bytes_in_the_clear():
    """CONNECT_IND, the packet that opens a connection, is public."""
    transcript = Transcript()
    connect_request(transcript, 1, "Stranger", "Implant")
    pdu = transcript.find("CONNECT_IND", "Stranger", 1)
    assert pdu.size_bytes == CONNECT_IND_BYTES == 34 and pdu.in_the_clear


def test_attacker_needs_only_one_of_the_two_private_keys():
    """If Shor recovers only the implant's key, the attacker can still rebuild the LTK."""
    full, transcript = QuantumOracle(), Transcript()
    ltk = pair_with_ecdh(transcript, "Reader", "Implant", full)
    implant_pub = transcript.find("Public Key", "Implant").payload
    partial = QuantumOracle()
    partial.register(full.recover_private_key(implant_pub), implant_pub)
    assert attacker_recover_ltk(transcript, partial, "Reader", "Implant") == ltk


def test_attacker_with_an_empty_oracle_gets_nothing():
    """Without any private key, the recording alone is useless."""
    transcript = Transcript()
    pair_with_ecdh(transcript, "Reader", "Implant")
    assert attacker_recover_ltk(transcript, QuantumOracle(), "Reader", "Implant") is None
