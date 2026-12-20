"""
monitor.py
==========
What the Guardian's radio can observe around the implant.

The Guardian listens to the BLE traffic near the patient. It cannot decrypt
other people's connections, but it can see who is talking to the implant,
how often, and how those connections end. These counts become the "radio"
columns of the dataset that the detector (Phase 5) will learn from.
"""
from latticeheart.core.protocol import PDU


def radio_features(pdus: list[PDU], implant: str, guardian: str, clinic: str) -> dict:
    """Summarizes one day of observed packets, ignoring the Guardian's own traffic."""
    others = [p for p in pdus if p.sender not in (implant, guardian)]
    strangers = {p.sender for p in others if p.sender != clinic}
    return {
        "radio_connect_requests": sum(p.name == "CONNECT_IND" for p in others),
        "radio_pairing_requests": sum(p.name == "Pairing Request" for p in others),
        "radio_commands": sum(p.name == "Command" for p in others),
        "radio_clinic_packets": sum(p.sender == clinic for p in others),
        "radio_unknown_devices": len(strangers),
        "radio_failed_encryptions": sum(p.name == "LL_TERMINATE_MIC_FAILURE" for p in pdus),
        "radio_rejections": sum(p.name == "LL_REJECT" for p in pdus),
    }
