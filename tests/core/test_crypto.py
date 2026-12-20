"""Tests for the cryptographic building blocks in crypto.py."""
import pytest

from latticeheart.core import crypto


def test_ecdh_both_sides_get_the_same_secret():
    """Diffie-Hellman: each side combines its private key with the other's public key."""
    priv_a, pub_a = crypto.generate_ecdh_keypair()
    priv_b, pub_b = crypto.generate_ecdh_keypair()
    assert crypto.ecdh_shared_secret(priv_a, pub_b) == crypto.ecdh_shared_secret(priv_b, pub_a)


def test_public_key_is_64_bytes_and_survives_the_round_trip():
    """The over-the-air form is X||Y (64 bytes) and can be loaded back."""
    _, pub = crypto.generate_ecdh_keypair()
    xy = crypto.serialize_ecdh_public_key(pub)
    assert len(xy) == 64
    assert crypto.serialize_ecdh_public_key(crypto.load_ecdh_public_key(xy)) == xy


def test_derive_key_is_deterministic_and_has_the_right_length():
    """Same secret and label give the same key; a different label gives a different key."""
    assert crypto.derive_key(b"s", b"a") == crypto.derive_key(b"s", b"a")
    assert crypto.derive_key(b"s", b"a") != crypto.derive_key(b"s", b"b")
    assert len(crypto.derive_key(b"s", b"a", length=32)) == 32


def test_each_connection_gets_its_own_session_key():
    """Different random values (SKD) at the start of a connection give different keys."""
    ltk = b"\x01" * 16
    assert crypto.derive_session_key(ltk, b"one") != crypto.derive_session_key(ltk, b"two")


def test_aes_ccm_round_trip():
    """What is encrypted with a key comes back the same with that key."""
    key = b"\x02" * 16
    nonce, ciphertext = crypto.encrypt_aes_ccm(key, b"heart data")
    assert len(nonce) == crypto.AES_CCM_NONCE_BYTES
    assert len(ciphertext) == len(b"heart data") + crypto.AES_CCM_TAG_BYTES
    assert crypto.decrypt_aes_ccm(key, nonce, ciphertext) == b"heart data"


def test_aes_ccm_rejects_wrong_key_and_changed_data():
    """The 4-byte integrity tag catches a wrong key and any changed byte."""
    key = b"\x02" * 16
    nonce, ciphertext = crypto.encrypt_aes_ccm(key, b"heart data")
    with pytest.raises(Exception):
        crypto.decrypt_aes_ccm(b"\x03" * 16, nonce, ciphertext)
    tampered = bytes([ciphertext[0] ^ 1]) + ciphertext[1:]
    with pytest.raises(Exception):
        crypto.decrypt_aes_ccm(key, nonce, tampered)


def test_ml_kem_handshake_sizes():
    """ML-KEM-768: 1184-byte encapsulation key, 1088-byte ciphertext, 32-byte secret."""
    result = crypto.ml_kem_768_handshake()
    assert len(result["encapsulation_key"]) == 1184
    assert len(result["ciphertext"]) == crypto.ML_KEM_768_CIPHERTEXT_BYTES
    assert len(result["secret"]) == 32


def test_seal_uses_a_fresh_key_every_time():
    """Sealing the same message twice gives two different packets."""
    ek, _ = crypto.ml_kem_768_keygen()
    assert crypto.seal(ek, b"same") != crypto.seal(ek, b"same")


def test_sealed_packet_needs_the_right_key_and_must_not_change():
    """Only the matching decapsulation key opens it, and a changed packet is refused."""
    ek, dk = crypto.ml_kem_768_keygen()
    _, other_dk = crypto.ml_kem_768_keygen()
    packet = crypto.seal(ek, b"reading")
    assert crypto.open_sealed(dk, packet) == b"reading"
    with pytest.raises(Exception):
        crypto.open_sealed(other_dk, packet)
    with pytest.raises(Exception):
        crypto.open_sealed(dk, packet[:-1] + bytes([packet[-1] ^ 1]))
