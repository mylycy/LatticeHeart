"""
air.py
======
The radio channel between the implant and the Guardian, and the Guardian's
simulated radio shield.

  Air     delivers every packet to the devices and, separately, keeps only
          what the spy's antenna managed to record.
  Shield  while on, makes some of the implant's packets unrecordable for the spy.

How lucky the spy is can be modelled in three ways (`spy=`). In all three,
the spy loses the same share of implant packets on average (`effectiveness`);
what changes is whether those losses are spread out or come in blocks:

  independent     each packet is a separate coin flip (the original model).
                  OPTIMISTIC: the spy almost never gets all the packets it needs.
  per_exchange    the coin is flipped once each time the shield turns on: the
                  spy gets the whole exchange or none of it (a spy whose
                  position or the radio conditions change from night to night).
  fixed_position  the coin is flipped once, for good: the spy is either always
                  jammed or never jammed (a spy that lives next door with a good
                  antenna). PESSIMISTIC, and probably closest to a targeted attack.
"""
import random

from latticeheart.core.protocol import PDU, Transcript


SPY_MODELS = ("independent", "per_exchange", "fixed_position")


class Shield:
    """
    Simulated radio shield owned by the Guardian.

    While it is on, each packet sent by the protected device (the implant)
    has a chance (`effectiveness`) of reaching the spy's antenna too damaged
    to record. The Guardian itself still receives the packet.

    ASSUMPTIONS (not proven, to be discussed in the study):
      - the Guardian knows the BLE hop sequence of its own connection, so it
        only needs to jam the current channel, only while the implant talks;
      - the Guardian can cancel its own jamming signal (full-duplex), so it
        still hears the implant. This has never been shown on a BLE wearable;
      - `effectiveness` stands for everything we cannot model here:
        distance, antennas (MIMO attackers can separate signals), power.
    The shield also only exists during exchanges the Guardian starts.

    `spy` chooses how the spy's luck is spread (see the top of this file).
    """

    def __init__(self, protects: str, effectiveness: float, rng: random.Random, spy: str = "independent"):
        """Creates a shield that protects one device's packets with the given effectiveness (0 to 1)."""
        if not 0.0 <= effectiveness <= 1.0:
            raise ValueError("effectiveness must be between 0 and 1")
        if spy not in SPY_MODELS:
            raise ValueError(f"spy must be one of {SPY_MODELS}")
        self.protects = protects
        self.effectiveness = effectiveness
        self.rng = rng
        self.spy = spy
        self.active = False
        self.activations = 0
        # For per_exchange and fixed_position: does the spy lose the implant's packets right now?
        self._spy_jammed = spy == "fixed_position" and rng.random() < effectiveness

    def on(self) -> None:
        """Turns the shield on and counts the activation (per_exchange: draws the spy's luck for this exchange)."""
        self.active = True
        self.activations += 1
        if self.spy == "per_exchange":
            self._spy_jammed = self.rng.random() < self.effectiveness

    def off(self) -> None:
        """Turns the shield off."""
        self.active = False

    def blocks(self, pdu: PDU) -> bool:
        """Decides whether the spy loses this packet."""
        if not (self.active and pdu.sender == self.protects):
            return False
        if self.spy == "independent":
            return self.rng.random() < self.effectiveness
        return self._spy_jammed


class Air:
    """
    The radio channel. Has the same `capture()` method as a Transcript, so the
    functions in protocol.py can "send" through it without any change.

      - `delivered`: every packet, as the legitimate devices received it
      - `recorded`:  only what the spy's antenna managed to record
      - `jammed`:    packets the shield kept away from the spy
    """

    def __init__(self):
        """Starts an empty channel with no shield."""
        self.delivered = Transcript()
        self.recorded = Transcript()
        self.jammed: list[PDU] = []
        self.shield: Shield | None = None

    def find(self, name: str, sender: str | None = None, session: int = 0) -> PDU:
        """Looks up a packet as the legitimate devices received it."""
        return self.delivered.find(name, sender, session)

    def capture(self, pdu: PDU) -> None:
        """Sends one packet: devices always get it, the spy only if the shield did not jam it."""
        self.delivered.capture(pdu)
        if self.shield is not None and self.shield.blocks(pdu):
            self.jammed.append(pdu)
        else:
            self.recorded.capture(pdu)
