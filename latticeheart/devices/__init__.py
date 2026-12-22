"""
devices
=======
The characters of the simulation as objects, each with its own keys and rules.
Everything happens inside one Python program: nothing touches a real radio.

  air.py       Air (radio channel + spy's antenna) and Shield (jamming)
  radio.py     RadioShield: the shield with a physical radio model
  implant.py   Implant: the pacemaker, unchanged
  guardian.py  Guardian: read-only post-quantum bridge
  phone.py     Phone: only carries sealed packets
  hospital.py  Hospital: the only one who can open them
"""
from latticeheart.devices.air import Air, Shield
from latticeheart.devices.guardian import Guardian
from latticeheart.devices.hospital import Hospital
from latticeheart.devices.implant import Implant
from latticeheart.devices.phone import Phone

__all__ = ["Air", "Shield", "Implant", "Guardian", "Phone", "Hospital"]
