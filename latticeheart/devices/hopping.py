"""
hopping.py
==========
Bluetooth Low Energy frequency hopping, and whether a spy can follow it.

A BLE connection does not stay on one frequency. It has 37 data channels
(2 MHz each) and jumps to another one at every "connection event" (every
few milliseconds). Both sides compute the next channel with a public rule,
the Channel Selection Algorithm (CSA), from a few connection parameters:

  - CSA #1 (Bluetooth 4.x): next = (last + hop increment) mod 37.
  - CSA #2 (Bluetooth 5): a pseudo-random channel computed from the
    connection's Access Address and the event counter.

The parameters (Access Address, hop increment, channel map, interval) are
sent IN THE CLEAR in the CONNECT_IND packet that starts the connection, on
one of the 3 advertising channels. So hopping is not secret: a spy that
hears the start of a connection can follow every jump.

What a recorder needs, for the "harvest now, decrypt later" attack:
  - at the clinic pairing: both public keys and both Pairing Random values
    (to recompute the LTK once a quantum computer breaks ECDH);
  - on each later night: LL_ENC_REQ and LL_ENC_RSP (they carry the random
    SKD and IV halves that turn the LTK into that night's session key) plus
    at least one packet of encrypted telemetry. Missing LL_ENC_REQ/RSP makes that night
    unreadable even with the LTK: the SKD halves are 128 random bits.

Spy models (all receive-only; nothing is transmitted):
  - one_dongle:    one cheap BLE sniffer. It listens on one advertising
                   channel and catches CONNECT_IND 1 time in 3. If it misses,
                   it parks on one data channel, waits until it has seen the
                   connection there a few times, works out the hop pattern
                   and follows from then on (as public tools like Sniffle do).
  - three_dongles: three sniffers, one per advertising channel. Always
                   catches CONNECT_IND and follows from the first event.
  - parked:        a narrow radio that stays on one data channel and never
                   follows (the naive case).
  - wideband:      a software radio wide enough to record all 80 MHz at
                   once. Hopping does not matter to it.

The Guardian's shield: the Guardian is the central side of the connection,
so it chose the parameters and knows every next channel. It only needs to
make noise on the current 2 MHz channel, instead of on all 37. A shield
object (Shield or RadioShield) decides per implant packet whether the spy
loses it, exactly as in the other scenarios.

Assumptions: one packet per side per event, 27-byte packets (no Data
Length Extension, so a 64-byte public key takes 3 packets), a 30 ms
interval, recovery after 3 sightings, and the spy is in range for the whole
connection. All are simplifications, not measurements.
"""
import math
import random
from dataclasses import dataclass, field

from latticeheart.core.protocol import PDU

DATA_CHANNELS = 37
ADVERTISING_CHANNELS = 3
CHANNEL_WIDTH_MHZ = 2
SPY_MODELS = ("one_dongle", "three_dongles", "parked", "wideband")


# --------------------------------------------------------------------------
# Channel selection algorithms (Bluetooth Core Specification, Vol 6, Part B)
# --------------------------------------------------------------------------

def csa1_channel(last_unmapped: int, hop: int, used: list[int]) -> tuple[int, int]:
    """
    CSA #1. Returns (channel to use, new unmapped channel).
    If the plain next channel is not in the channel map, it is remapped
    onto the used channels.
    """
    unmapped = (last_unmapped + hop) % DATA_CHANNELS
    if unmapped in used:
        return unmapped, unmapped
    return used[unmapped % len(used)], unmapped


def _perm(value: int) -> int:
    """Reverses the bit order inside each of the two bytes (CSA #2 'PERM')."""
    out = 0
    for shift in (0, 8):
        byte = (value >> shift) & 0xFF
        out |= int(f"{byte:08b}"[::-1], 2) << shift
    return out


def _mam(a: int, b: int) -> int:
    """Multiply, add, modulo 2^16 (CSA #2 'MAM')."""
    return (17 * a + b) & 0xFFFF


def csa2_channel(counter: int, access_address: int, used: list[int]) -> int:
    """CSA #2: the channel for one connection event, from the Access Address and the event counter."""
    channel_id = ((access_address >> 16) ^ (access_address & 0xFFFF)) & 0xFFFF
    u = (counter ^ channel_id) & 0xFFFF
    for _ in range(3):
        u = _mam(_perm(u), channel_id)
    prn = u ^ channel_id
    unmapped = prn % DATA_CHANNELS
    if unmapped in used:
        return unmapped
    return used[(len(used) * prn) >> 16]


@dataclass
class Connection:
    """The public parameters of one BLE connection (sent in the clear in CONNECT_IND)."""

    access_address: int
    hop: int
    used: list[int]
    csa: int = 2
    interval_ms: float = 30.0

    @classmethod
    def random(cls, rng: random.Random, channels: int = DATA_CHANNELS, csa: int = 2,
               interval_ms: float = 30.0) -> "Connection":
        """A new connection with random parameters, using `channels` of the 37 data channels."""
        if not 2 <= channels <= DATA_CHANNELS:
            raise ValueError("channels must be between 2 and 37")
        if csa not in (1, 2):
            raise ValueError("csa must be 1 or 2")
        used = sorted(rng.sample(range(DATA_CHANNELS), channels))
        return cls(rng.getrandbits(32), rng.randint(5, 16), used, csa, interval_ms)

    def channels(self, events: int) -> list[int]:
        """The data channel of each connection event, in order."""
        if self.csa == 2:
            return [csa2_channel(k, self.access_address, self.used) for k in range(events)]
        out, unmapped = [], 0
        for _ in range(events):
            channel, unmapped = csa1_channel(unmapped, self.hop, self.used)
            out.append(channel)
        return out


# --------------------------------------------------------------------------
# What goes over the air
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class AirPacket:
    """One link-layer packet in a connection event."""

    name: str
    sender: str
    needed: bool        # the recorder needs this exact packet to break the pairing / open the night
    data: bool = False  # health data: the night leaks something if at least one of these is recorded


def pairing_packets() -> list[AirPacket]:
    """The clinic pairing (LE Secure Connections), split into 27-byte packets."""
    g, i = "Guardian", "Implant"
    out = [AirPacket("Pairing Request", g, False), AirPacket("Pairing Response", i, False)]
    out += [AirPacket(f"Public Key {n}/3", g, True) for n in (1, 2, 3)]
    out += [AirPacket(f"Public Key {n}/3", i, True) for n in (1, 2, 3)]
    out += [AirPacket("Pairing Confirm", i, False), AirPacket("Pairing Random", g, True),
            AirPacket("Pairing Random", i, True), AirPacket("DHKey Check", g, False),
            AirPacket("DHKey Check", i, False)]
    return out


def night_packets(telemetry_packets: int = 6) -> list[AirPacket]:
    """A nightly read: start encryption, then the encrypted telemetry from the implant."""
    out = [AirPacket("LL_ENC_REQ", "Guardian", True), AirPacket("LL_ENC_RSP", "Implant", True),
           AirPacket("LL_START_ENC_REQ", "Implant", False), AirPacket("LL_START_ENC_RSP", "Guardian", False),
           AirPacket("Read request", "Guardian", False)]
    out += [AirPacket(f"Telemetry {n}/{telemetry_packets}", "Implant", False, data=True)
            for n in range(1, telemetry_packets + 1)]
    return out


def schedule(packets: list[AirPacket], setup_events: int = 2) -> list[tuple[int, AirPacket]]:
    """
    Places packets into connection events: the first `setup_events` events
    carry only empty link-layer packets, then the Guardian (central) speaks
    first in an event and the implant answers in the same event.
    """
    out, event, i = [], setup_events, 0
    while i < len(packets):
        first = packets[i]
        if first.sender == "Guardian":
            out.append((event, first))
            i += 1
            if i < len(packets) and packets[i].sender == "Implant":
                out.append((event, packets[i]))
                i += 1
        else:
            out.append((event, first))
            i += 1
        event += 1
    return out


# --------------------------------------------------------------------------
# The spy
# --------------------------------------------------------------------------

@dataclass
class SpyResult:
    """What the spy got from one connection."""

    model: str
    caught_connect_ind: bool
    following_from_event: int | None
    recorded: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)
    jammed: list[str] = field(default_factory=list)
    data_recorded: int = 0
    data_packets: int = 0
    log: list[dict] = field(default_factory=list)

    @property
    def success(self) -> bool:
        """True if every needed packet was recorded, and at least one data packet if there were any."""
        return not self.missed and not self.jammed and (self.data_packets == 0 or self.data_recorded > 0)


def spy_on_connection(connection: Connection, packets: list[AirPacket], model: str, rng: random.Random,
                      shield=None, session: int = 0, sightings_needed: int = 3) -> SpyResult:
    """
    Runs one connection past one spy and returns what it recorded.

    `shield`: optional Shield/RadioShield, already switched on by the caller;
    it decides, per implant packet the spy could hear, whether the Guardian's
    noise on that channel made it unreadable.
    """
    if model not in SPY_MODELS:
        raise ValueError(f"model must be one of {SPY_MODELS}")
    timeline = schedule(packets)
    events = timeline[-1][0] + 1 if timeline else 0
    channels = connection.channels(events)

    caught = model == "three_dongles" or (model == "one_dongle" and rng.random() < 1 / ADVERTISING_CHANNELS)
    parked_on = rng.choice(connection.used)
    following = 0 if caught or model == "wideband" else None

    if model == "one_dongle" and not caught:
        seen = 0
        for event, channel in enumerate(channels):
            if channel == parked_on:
                seen += 1
                if seen >= sightings_needed:
                    following = event + 1
                    break

    result = SpyResult(model, caught, following)
    for event, packet in timeline:
        channel = channels[event]
        if model == "parked":
            hears = channel == parked_on
        else:
            hears = (following is not None and event >= following) or channel == parked_on and model == "one_dongle"
        jammed = False
        if hears and shield is not None and packet.sender == "Implant":
            pdu = PDU("hopping", packet.name, "Implant", b"", False, session)
            jammed = shield.blocks(pdu)
        status = "recorded" if hears and not jammed else ("jammed" if hears else "missed")
        result.log.append({"event": event, "channel": channel, "packet": packet.name, "sender": packet.sender,
                           "spy_channel": "all" if model == "wideband" or (following is not None and event >= following)
                           else parked_on, "status": status})
        if packet.needed:
            {"recorded": result.recorded, "jammed": result.jammed, "missed": result.missed}[status].append(packet.name)
        if packet.data:
            result.data_packets += 1
            result.data_recorded += status == "recorded"
    return result


def jam_power_saving_db(used_channels: int = DATA_CHANNELS) -> float:
    """How much less total noise power the Guardian needs by jamming one channel instead of all used ones."""
    return round(10 * math.log10(used_channels), 1)


def follow_delay_ms(connection: Connection, rng: random.Random, sightings_needed: int = 3, events: int = 5000) -> float | None:
    """Time a one-dongle spy that missed CONNECT_IND needs before it can follow (None if never within `events`)."""
    parked_on = rng.choice(connection.used)
    seen = 0
    for event, channel in enumerate(connection.channels(events)):
        if channel == parked_on:
            seen += 1
            if seen >= sightings_needed:
                return (event + 1) * connection.interval_ms
    return None
