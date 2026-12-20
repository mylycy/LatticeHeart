"""
phone.py
========
The patient's phone: only a carrier. It moves sealed packets from the
Guardian to the hospital and holds no key that opens them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from latticeheart.core.telemetry import DailyTelemetry

if TYPE_CHECKING:
    from latticeheart.devices.hospital import Hospital


@dataclass
class Phone:
    """Only carries sealed packets to the hospital. Holds no key that opens them."""
    carried: list[bytes] = field(default_factory=list)
    uploaded: list[bytes] = field(default_factory=list)  # what an internet spy could record

    def carry(self, packet: bytes) -> None:
        """Keeps a sealed packet until the next upload."""
        self.carried.append(packet)

    def upload_to(self, hospital: "Hospital") -> list[DailyTelemetry]:
        """Hands every carried packet to the hospital and returns what the hospital read."""
        readings = []
        while self.carried:
            packet = self.carried.pop(0)
            self.uploaded.append(packet)
            readings.append(hospital.receive(packet))
        return readings
