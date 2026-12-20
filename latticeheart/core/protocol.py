"""
protocol.py
===========
A simplified model of BLE Secure Connections, based on the Bluetooth Core
Specification (Vol 3, Part H: Security Manager Protocol, and Vol 6, Part B:
Link Layer encryption).

Pairing happens once and creates the Long Term Key (LTK):

  PHASE 1 - feature exchange (Pairing Request / Response) ..... in the clear
  PHASE 2 - key agreement (ECDH P-256, or ML-KEM in our design) in the clear
  PHASE 3 - key distribution ................................... encrypted

After pairing, every later connection (for example a nightly telemetry
read) starts encryption from the same LTK:

  LL_ENC_REQ / LL_ENC_RSP (random session values, SKD) ......... in the clear
  Data packets (telemetry) ..................................... encrypted

This is NOT a complete implementation: the f4/f5/f6 functions of the spec
are replaced by HKDF. What IS faithful is the order of the messages, their
sizes, and which ones travel in the clear. That is what matters to answer
"what can someone who records the radio get, today or in the future?".

Roles: the *central* starts the connection (the reader, phone or Guardian)
and the *peripheral* answers (the implant).
"""
import os
from dataclasses import dataclass, field

from latticeheart.core import crypto

# --- Pairing Request / Response fields (Core Spec Vol 3, Part H, 3.5.1) ----
SMP_PAIRING_REQUEST = 0x01
SMP_PAIRING_RESPONSE = 0x02
IO_CAP_NO_INPUT_NO_OUTPUT = 0x03  # implants have no screen or keyboard -> "Just Works"
OOB_NOT_PRESENT = 0x00
AUTHREQ_BONDING = 0x01            # bits 0-1: keep the keys for later (bonding)
AUTHREQ_SECURE_CONNECTIONS = 0x08  # bit 3: use LE Secure Connections (ECDH P-256)
MAX_ENCRYPTION_KEY_SIZE = 0x10    # 16 bytes = AES-128
KEY_DIST_ENC_ID_SIGN = 0x07       # distribute EncKey, IdKey and SignKey

# Fixed-size fields
NONCE_BYTES = 16          # Pairing Random (Na / Nb)
CHECK_BYTES = 16          # Pairing Confirm and DHKey Check values
SKD_BYTES = 8             # session key diversifier, one from each side
IV_BYTES = 4              # initialization vector, one from each side


@dataclass
class PDU:
    """One packet seen on the air. `payload` is exactly what a recorder would capture."""
    phase: str
    name: str
    sender: str
    payload: bytes
    in_the_clear: bool
    session: int = 0  # 0 = pairing; 1, 2, 3... = later connections

    @property
    def size_bytes(self) -> int:
        """How many bytes this packet takes on the air."""
        return len(self.payload)


@dataclass
class Transcript:
    """Everything that went over the air, in order. This is what an attacker records."""
    pdus: list = field(default_factory=list)

    def capture(self, pdu: PDU) -> None:
        """Adds one packet to the end of the recording."""
        self.pdus.append(pdu)

    def find(self, name: str, sender: str | None = None, session: int = 0) -> PDU:
        """Returns the first PDU with this name (and sender, if given) in a session."""
        for pdu in self.pdus:
            if pdu.name == name and pdu.session == session and (sender is None or pdu.sender == sender):
                return pdu
        raise LookupError(f"{name!r} from {sender!r} not found in session {session}")

    @property
    def total_bytes(self) -> int:
        """Total bytes recorded."""
        return sum(p.size_bytes for p in self.pdus)

    @property
    def bytes_in_the_clear(self) -> int:
        """Bytes that were sent without encryption."""
        return sum(p.size_bytes for p in self.pdus if p.in_the_clear)

    @property
    def sessions(self) -> list[int]:
        """Numbers of the later connections in the recording (pairing excluded)."""
        return sorted({p.session for p in self.pdus if p.session > 0})


class QuantumOracle:
    """
    Stand-in for Shor's algorithm.

    We cannot run Shor's algorithm: no quantum computer big enough exists
    yet. So the simulator "cheats" in a controlled way: every ECDH key pair
    created in the simulation is registered here, and the attacker can ask
    for the private key that matches a public key it captured. That is
    exactly the power Shor's algorithm would give against P-256.

    ML-KEM keys are never registered, because Shor's algorithm does not
    solve the lattice problem ML-KEM is built on.
    """

    def __init__(self):
        """Starts with no keys registered."""
        self._private_keys: dict[bytes, object] = {}

    def register(self, private_key, public_key_bytes: bytes) -> None:
        """Remembers which private key belongs to a public key."""
        self._private_keys[public_key_bytes] = private_key

    def recover_private_key(self, public_key_bytes: bytes):
        """Gives the private key for a captured public key, or None (what Shor would do)."""
        return self._private_keys.get(public_key_bytes)


# --- Pairing -----------------------------------------------------------------

def pairing_phase1(transcript: Transcript, central: str, peripheral: str) -> None:
    """Pairing Request (central) and Pairing Response (peripheral): 7 bytes each, in the clear."""
    auth_req = AUTHREQ_BONDING | AUTHREQ_SECURE_CONNECTIONS
    common = [IO_CAP_NO_INPUT_NO_OUTPUT, OOB_NOT_PRESENT, auth_req,
              MAX_ENCRYPTION_KEY_SIZE, KEY_DIST_ENC_ID_SIGN, KEY_DIST_ENC_ID_SIGN]
    request = bytes([SMP_PAIRING_REQUEST, *common])
    response = bytes([SMP_PAIRING_RESPONSE, *common])
    transcript.capture(PDU("Phase 1", "Pairing Request", central, request, True))
    transcript.capture(PDU("Phase 1", "Pairing Response", peripheral, response, True))


def _ltk_from_secret(secret: bytes, nonce_central: bytes, nonce_peripheral: bytes, label: bytes) -> bytes:
    """The LTK depends on the shared secret plus the two public nonces (like f5 in the spec)."""
    return crypto.derive_key(secret + nonce_central + nonce_peripheral, info=label)


def pairing_phase2_ecdh(transcript: Transcript, central: str, peripheral: str,
                        oracle: QuantumOracle | None = None) -> bytes:
    """
    ECDH P-256 key agreement, "Just Works" method. Returns the LTK.

    Over the air: both public keys (64 bytes each), a confirm value, both
    random nonces and both DHKey Checks. All in the clear. The private keys
    never leave the devices.
    """
    priv_c, pub_c = crypto.generate_ecdh_keypair()
    priv_p, pub_p = crypto.generate_ecdh_keypair()
    pub_c_bytes = crypto.serialize_ecdh_public_key(pub_c)
    pub_p_bytes = crypto.serialize_ecdh_public_key(pub_p)
    if oracle is not None:
        oracle.register(priv_c, pub_c_bytes)
        oracle.register(priv_p, pub_p_bytes)

    transcript.capture(PDU("Phase 2", "Public Key", central, pub_c_bytes, True))
    transcript.capture(PDU("Phase 2", "Public Key", peripheral, pub_p_bytes, True))

    nonce_c, nonce_p = os.urandom(NONCE_BYTES), os.urandom(NONCE_BYTES)
    confirm = crypto.derive_key(pub_p_bytes + pub_c_bytes + nonce_p, info=b"f4-confirm")
    transcript.capture(PDU("Phase 2", "Pairing Confirm", peripheral, confirm, True))
    transcript.capture(PDU("Phase 2", "Pairing Random", central, nonce_c, True))
    transcript.capture(PDU("Phase 2", "Pairing Random", peripheral, nonce_p, True))

    dhkey = crypto.ecdh_shared_secret(priv_c, pub_p)
    assert dhkey == crypto.ecdh_shared_secret(priv_p, pub_c)
    check_c = crypto.derive_key(dhkey + nonce_c + nonce_p, info=b"f6-check-central")
    check_p = crypto.derive_key(dhkey + nonce_p + nonce_c, info=b"f6-check-peripheral")
    transcript.capture(PDU("Phase 2", "DHKey Check", central, check_c, True))
    transcript.capture(PDU("Phase 2", "DHKey Check", peripheral, check_p, True))

    return _ltk_from_secret(dhkey, nonce_c, nonce_p, b"ble-ltk")


def pairing_phase2_ml_kem(transcript: Transcript, central: str, peripheral: str) -> bytes:
    """
    Our proposed replacement: ML-KEM-768 in the same place as ECDH. Returns the LTK.

    This is NOT part of the Bluetooth standard today. It is used for the
    Guardian <-> hospital leg, where both ends are new devices we control.
    """
    result = crypto.ml_kem_768_handshake()
    transcript.capture(PDU("Phase 2 (PQC)", "Encapsulation Key", peripheral, result["encapsulation_key"], True))
    transcript.capture(PDU("Phase 2 (PQC)", "Ciphertext", central, result["ciphertext"], True))
    nonce_c, nonce_p = os.urandom(NONCE_BYTES), os.urandom(NONCE_BYTES)
    transcript.capture(PDU("Phase 2 (PQC)", "Pairing Random", central, nonce_c, True))
    transcript.capture(PDU("Phase 2 (PQC)", "Pairing Random", peripheral, nonce_p, True))
    return _ltk_from_secret(result["secret"], nonce_c, nonce_p, b"ble-ltk-pqc")


def pairing_phase3_key_distribution(transcript: Transcript, peripheral: str, ltk: bytes) -> None:
    """Identity and signing keys (IRK, CSRK): the first encrypted packet of pairing."""
    keys = os.urandom(32)  # simulated IRK + CSRK, 16 bytes each
    session_key = crypto.derive_session_key(ltk, b"pairing")
    nonce, ciphertext = crypto.encrypt_aes_ccm(session_key, keys)
    transcript.capture(PDU("Phase 3", "Key Distribution", peripheral, nonce + ciphertext, False))


def pair_with_ecdh(transcript: Transcript, central: str, peripheral: str,
                   oracle: QuantumOracle | None = None) -> bytes:
    """Runs the 3 pairing phases with ECDH (today's BLE). Returns the LTK."""
    pairing_phase1(transcript, central, peripheral)
    ltk = pairing_phase2_ecdh(transcript, central, peripheral, oracle)
    pairing_phase3_key_distribution(transcript, peripheral, ltk)
    return ltk


def pair_with_ml_kem(transcript: Transcript, central: str, peripheral: str) -> bytes:
    """Runs the 3 pairing phases with ML-KEM (our proposal). Returns the LTK."""
    pairing_phase1(transcript, central, peripheral)
    ltk = pairing_phase2_ml_kem(transcript, central, peripheral)
    pairing_phase3_key_distribution(transcript, peripheral, ltk)
    return ltk


# --- Later connections ---------------------------------------------------------

def encrypted_session(transcript: Transcript, session: int, central: str, peripheral: str,
                      ltk: bytes, payload: bytes) -> None:
    """
    One later connection that reuses the bonded LTK, for example a nightly
    telemetry read. The implant (peripheral) sends `payload` encrypted.
    """
    skd_c, iv_c = os.urandom(SKD_BYTES), os.urandom(IV_BYTES)
    skd_p, iv_p = os.urandom(SKD_BYTES), os.urandom(IV_BYTES)
    transcript.capture(PDU("Session", "LL_ENC_REQ", central, skd_c + iv_c, True, session))
    transcript.capture(PDU("Session", "LL_ENC_RSP", peripheral, skd_p + iv_p, True, session))

    session_key = crypto.derive_session_key(ltk, skd_c + skd_p)
    nonce, ciphertext = crypto.encrypt_aes_ccm(session_key, payload)
    transcript.capture(PDU("Session", "Data", peripheral, nonce + ciphertext, False, session))


# --- What a recording attacker can do later -------------------------------------

def attacker_recover_ltk(transcript: Transcript, oracle: QuantumOracle,
                         central: str, peripheral: str) -> bytes | None:
    """
    "Harvest now, decrypt later": uses only the recorded transcript plus the
    quantum oracle to rebuild the LTK. Returns None if it is not possible.

    The attacker needs BOTH public keys from the recording: one to recover
    a private key with Shor, and the other to redo the Diffie-Hellman step.
    """
    try:
        pub_c_bytes = transcript.find("Public Key", central).payload
        pub_p_bytes = transcript.find("Public Key", peripheral).payload
        nonce_c = transcript.find("Pairing Random", central).payload
        nonce_p = transcript.find("Pairing Random", peripheral).payload
    except LookupError:
        return None  # no ECDH exchange in the recording (for example, ML-KEM was used)

    private_key = oracle.recover_private_key(pub_c_bytes)
    peer_public = pub_p_bytes
    if private_key is None:
        private_key = oracle.recover_private_key(pub_p_bytes)
        peer_public = pub_c_bytes
    if private_key is None:
        return None

    dhkey = crypto.ecdh_shared_secret(private_key, crypto.load_ecdh_public_key(peer_public))
    return _ltk_from_secret(dhkey, nonce_c, nonce_p, b"ble-ltk")


def decrypt_session(transcript: Transcript, session: int, ltk: bytes,
                    central: str, peripheral: str) -> bytes:
    """
    Decrypts one connection from a transcript, given the LTK.

    Used by legitimate devices (the Guardian, with its own LTK) and by the
    attacker (with a rebuilt LTK). Raises LookupError if a needed packet is
    missing from the transcript, and an exception if the LTK is wrong.
    """
    enc_req = transcript.find("LL_ENC_REQ", central, session).payload
    enc_rsp = transcript.find("LL_ENC_RSP", peripheral, session).payload
    data = transcript.find("Data", peripheral, session).payload
    session_key = crypto.derive_session_key(ltk, enc_req[:SKD_BYTES] + enc_rsp[:SKD_BYTES])
    nonce, ciphertext = data[:crypto.AES_CCM_NONCE_BYTES], data[crypto.AES_CCM_NONCE_BYTES:]
    return crypto.decrypt_aes_ccm(session_key, nonce, ciphertext)


# --- Commands and bare connections (used by Phase 4 attacks and clinic visits) ---

CONNECT_IND_BYTES = 34        # BLE CONNECT_IND advertising-channel packet
OPCODE_SET_LOWER_RATE = 0x01  # our own simplified command format: [opcode, value]


def connect_request(transcript: Transcript, session: int, central: str, peripheral: str) -> None:
    """A central asks the implant to open a connection (CONNECT_IND), in the clear."""
    transcript.capture(PDU("Link", "CONNECT_IND", central, os.urandom(CONNECT_IND_BYTES), True, session))


def start_encryption(transcript: Transcript, session: int, central: str, peripheral: str) -> None:
    """LL_ENC_REQ / LL_ENC_RSP: both sides send fresh random session values (SKD + IV)."""
    transcript.capture(PDU("Session", "LL_ENC_REQ", central, os.urandom(SKD_BYTES + IV_BYTES), True, session))
    transcript.capture(PDU("Session", "LL_ENC_RSP", peripheral, os.urandom(SKD_BYTES + IV_BYTES), True, session))


def session_key_for(transcript: Transcript, session: int, ltk: bytes, central: str, peripheral: str) -> bytes:
    """Rebuilds the session key of one connection from the LTK and that connection's random values."""
    enc_req = transcript.find("LL_ENC_REQ", central, session).payload
    enc_rsp = transcript.find("LL_ENC_RSP", peripheral, session).payload
    return crypto.derive_session_key(ltk, enc_req[:SKD_BYTES] + enc_rsp[:SKD_BYTES])


def send_command(transcript: Transcript, session: int, central: str, peripheral: str,
                 ltk: bytes, command: bytes) -> PDU:
    """A central sends one encrypted command to the implant. Returns the command packet."""
    start_encryption(transcript, session, central, peripheral)
    nonce, ciphertext = crypto.encrypt_aes_ccm(session_key_for(transcript, session, ltk, central, peripheral), command)
    pdu = PDU("Session", "Command", central, nonce + ciphertext, False, session)
    transcript.capture(pdu)
    return pdu
