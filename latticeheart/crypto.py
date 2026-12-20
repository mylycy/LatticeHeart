"""
crypto.py
=========
Cryptographic building blocks used by the simulator.

This module only does math: no printing and no protocol logic. If you want
to swap a curve, a KEM or a cipher, this is the only file to change.
"""
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESCCM, AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from kyber_py.ml_kem import ML_KEM_768

# BLE link-layer encryption uses AES-CCM with a 13-byte nonce and a 4-byte MIC.
AES_CCM_NONCE_BYTES = 13
AES_CCM_TAG_BYTES = 4
ML_KEM_768_CIPHERTEXT_BYTES = 1088


# --- ECDH P-256 (what BLE Secure Connections uses today) -------------------

def generate_ecdh_keypair():
    """Creates an ECDH P-256 key pair, the curve used by BLE Secure Connections."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    return private_key, private_key.public_key()


def serialize_ecdh_public_key(public_key) -> bytes:
    """Returns the 64-byte X||Y form that BLE sends over the air (no 0x04 prefix)."""
    return public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)[1:]


def load_ecdh_public_key(xy: bytes):
    """Rebuilds a public-key object from the 64 bytes captured over the air."""
    return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + xy)


def ecdh_shared_secret(private_key, peer_public_key) -> bytes:
    """Runs the Diffie-Hellman step and returns the raw shared secret (DHKey)."""
    return private_key.exchange(ec.ECDH(), peer_public_key)


# --- ML-KEM-768 (the post-quantum replacement) -----------------------------

def ml_kem_768_handshake() -> dict:
    """
    Runs a full ML-KEM-768 exchange (key generation, encapsulation and
    decapsulation) and returns what goes over the air plus the shared secret.
    """
    encapsulation_key, decapsulation_key = ML_KEM_768.keygen()
    secret, ciphertext = ML_KEM_768.encaps(encapsulation_key)
    assert ML_KEM_768.decaps(decapsulation_key, ciphertext) == secret
    return {"encapsulation_key": encapsulation_key, "ciphertext": ciphertext, "secret": secret}


# --- Key derivation and symmetric encryption -------------------------------

def derive_key(secret: bytes, info: bytes, length: int = 16) -> bytes:
    """Derives a key from a shared secret with HKDF-SHA256 (simplified stand-in for BLE f5)."""
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=None, info=info).derive(secret)


def derive_session_key(ltk: bytes, session_diversifier: bytes) -> bytes:
    """
    Derives the per-connection session key from the Long Term Key.

    In real BLE, both sides exchange random values (SKD) in the clear when a
    connection starts, and the session key is AES(LTK, SKD). Anyone who knows
    the LTK and recorded the SKD can therefore rebuild every session key.
    We use HKDF here, which has the same property.
    """
    return derive_key(ltk + session_diversifier, info=b"ble-session-key")


def encrypt_aes_ccm(key: bytes, plaintext: bytes) -> tuple[bytes, bytes]:
    """Encrypts with AES-CCM (4-byte tag, as in BLE). Returns (nonce, ciphertext)."""
    nonce = os.urandom(AES_CCM_NONCE_BYTES)
    return nonce, AESCCM(key, tag_length=AES_CCM_TAG_BYTES).encrypt(nonce, plaintext, None)


def decrypt_aes_ccm(key: bytes, nonce: bytes, ciphertext: bytes) -> bytes:
    """Decrypts AES-CCM. Raises an exception if the key is wrong or the data was changed."""
    return AESCCM(key, tag_length=AES_CCM_TAG_BYTES).decrypt(nonce, ciphertext, None)


# --- Sealing a message for one recipient with ML-KEM (Guardian -> hospital) ---

def ml_kem_768_keygen() -> tuple[bytes, bytes]:
    """Creates the recipient's long-term ML-KEM-768 key pair: (encapsulation_key, decapsulation_key)."""
    return ML_KEM_768.keygen()


def seal(encapsulation_key: bytes, plaintext: bytes) -> bytes:
    """
    Encrypts `plaintext` so that ONLY the holder of the matching decapsulation
    key can read it. Output = ML-KEM ciphertext (1088 B) + nonce (12 B) + AES-GCM data.

    Each call creates a fresh shared secret, so every packet has its own key.
    """
    secret, kem_ciphertext = ML_KEM_768.encaps(encapsulation_key)
    key = derive_key(secret, info=b"latticeheart-seal", length=32)
    nonce = os.urandom(12)
    return kem_ciphertext + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def open_sealed(decapsulation_key: bytes, packet: bytes) -> bytes:
    """Reverses seal(). Raises an exception if the key is wrong or the packet was changed."""
    kem_ciphertext, nonce, data = packet[:ML_KEM_768_CIPHERTEXT_BYTES], \
        packet[ML_KEM_768_CIPHERTEXT_BYTES:ML_KEM_768_CIPHERTEXT_BYTES + 12], \
        packet[ML_KEM_768_CIPHERTEXT_BYTES + 12:]
    secret = ML_KEM_768.decaps(decapsulation_key, kem_ciphertext)
    key = derive_key(secret, info=b"latticeheart-seal", length=32)
    return AESGCM(key).decrypt(nonce, data, None)
