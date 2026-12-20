"""
air.py
======
The radio channel between the implant and the Guardian, and the Guardian's
simulated radio shield.

  Air     delivers every packet to the devices and, separately, keeps only
          what the spy's antenna managed to record.
  Shield  while on, makes some of the implant's packets unrecordable for the spy.
"""
import random

from latticeheart.core.protocol import PDU, Transcript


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
    """

    def __init__(self, protects: str, effectiveness: float, rng: random.Random):
        """Creates a shield that protects one device's packets with the given effectiveness (0 to 1)."""
        if not 0.0 <= effectiveness <= 1.0:
            raise ValueError("effectiveness must be between 0 and 1")
        self.protects = protects
        self.effectiveness = effectiveness
        self.rng = rng
        self.active = False
        self.activations = 0

    def on(self) -> None:
        """Turns the shield on and counts the activation."""
        self.active = True
        self.activations += 1

    def off(self) -> None:
        """Turns the shield off."""
        self.active = False

    def blocks(self, pdu: PDU) -> bool:
        """Decides, packet by packet, whether the spy loses this packet."""
        return self.active and pdu.sender == self.protects and self.rng.random() < self.effectiveness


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
