"""
telemetry.py
============
Synthetic (made-up) daily telemetry from a pacemaker.

Real implants report things like battery status, heart rate, how often
they paced the heart, lead impedance and recorded arrhythmia episodes.
We generate plausible values so that the simulator encrypts something that
looks like real clinical data instead of a fixed test string.

IMPORTANT: these numbers are synthetic. They are NOT taken from any real
patient or any real manufacturer's format. The binary layout below is our
own compact design, sized to be similar to a short telemetry packet.
"""
import random
import struct
from dataclasses import asdict, dataclass, field
from enum import IntEnum


class EpisodeType(IntEnum):
    """Kinds of arrhythmia episodes a pacemaker commonly records."""
    ATRIAL_FIBRILLATION = 1
    ATRIAL_TACHYCARDIA = 2
    VENTRICULAR_TACHYCARDIA = 3
    HIGH_VENTRICULAR_RATE = 4


@dataclass
class Episode:
    type: EpisodeType
    duration_seconds: int
    max_heart_rate_bpm: int


@dataclass
class DailyTelemetry:
    """One day of data, as the implant would hand it over during a nightly read."""
    day: int                      # days since implant
    battery_percent: float
    heart_rate_avg_bpm: int
    heart_rate_min_bpm: int
    heart_rate_max_bpm: int
    pacing_percent: int           # share of beats the pacemaker had to trigger
    lead_impedance_ohms: int
    episodes: list[Episode] = field(default_factory=list)

    # Binary layout: header + one record per episode (little-endian).
    _HEADER = struct.Struct("<HHBBBBHB")   # 11 bytes
    _EPISODE = struct.Struct("<BIB")        # 6 bytes each

    def to_bytes(self) -> bytes:
        """Compact form that goes inside the encrypted radio packet."""
        header = self._HEADER.pack(
            self.day,
            round(self.battery_percent * 100),  # stored in hundredths of a percent
            self.heart_rate_avg_bpm,
            self.heart_rate_min_bpm,
            self.heart_rate_max_bpm,
            self.pacing_percent,
            self.lead_impedance_ohms,
            len(self.episodes),
        )
        body = b"".join(self._EPISODE.pack(e.type, e.duration_seconds, e.max_heart_rate_bpm)
                        for e in self.episodes)
        return header + body

    @classmethod
    def from_bytes(cls, data: bytes) -> "DailyTelemetry":
        """Reads back what to_bytes produced (used by the attacker after decrypting)."""
        day, battery, hr_avg, hr_min, hr_max, pacing, impedance, count = cls._HEADER.unpack_from(data)
        episodes = []
        offset = cls._HEADER.size
        for _ in range(count):
            ep_type, duration, max_hr = cls._EPISODE.unpack_from(data, offset)
            episodes.append(Episode(EpisodeType(ep_type), duration, max_hr))
            offset += cls._EPISODE.size
        return cls(day, battery / 100, hr_avg, hr_min, hr_max, pacing, impedance, episodes)

    def to_dict(self) -> dict:
        """Plain dictionary, handy for reports and JSON."""
        data = asdict(self)
        for episode in data["episodes"]:
            episode["type"] = EpisodeType(episode["type"]).name
        return data


class TelemetryGenerator:
    """
    Produces one DailyTelemetry per day for a simulated patient.

    Pass a `seed` to get the same patient every run (useful for tests).
    """

    BATTERY_LIFE_DAYS = 10 * 365     # assume about 10 years until replacement
    EPISODE_CHANCE_PER_DAY = 0.05    # roughly one episode every 20 days

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)
        self.resting_rate = self.rng.randint(60, 75)
        self.base_pacing = self.rng.randint(5, 60)
        self.base_impedance = self.rng.randint(400, 800)

    def day(self, day: int) -> DailyTelemetry:
        rng = self.rng
        battery = min(100.0, max(0.0, 100.0 * (1 - day / self.BATTERY_LIFE_DAYS) + rng.uniform(-0.3, 0.3)))
        avg = self.resting_rate + rng.randint(-4, 6)
        episodes = []
        if rng.random() < self.EPISODE_CHANCE_PER_DAY:
            ep_type = rng.choice(list(EpisodeType))
            episodes.append(Episode(ep_type, rng.randint(10, 3600), rng.randint(130, 210)))
        return DailyTelemetry(
            day=day,
            battery_percent=round(battery, 2),
            heart_rate_avg_bpm=avg,
            heart_rate_min_bpm=avg - rng.randint(8, 15),
            heart_rate_max_bpm=avg + rng.randint(30, 60),
            pacing_percent=min(100, max(0, self.base_pacing + rng.randint(-5, 5))),
            lead_impedance_ohms=self.base_impedance + rng.randint(-20, 20),
            episodes=episodes,
        )
