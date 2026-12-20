"""
detection.py
============
Phase 5: three ways for the Guardian to decide "something is wrong today".

  RuleDetector       fixed rules written by hand, in the spirit of MedMon
                     (Zhang, Raghunathan and Jha, 2013). No learning.
  PatientBaseline    tiny per-patient anomaly model: learns the median and
                     spread of each column from the patient's first days,
                     then flags days that fall far outside them. It stores
                     two numbers per column, so it fits a small chip.
  GlobalForest       Isolation Forest (scikit-learn) trained once on normal
                     days from other patients. Bigger, not personalized.

All three run in "clinic mode" on clinic days: they stay quiet, because
setting changes at the clinic are expected (see the roadmap decisions).

Each detector returns, for every row, (alert: bool, reason: str).
"""
import statistics

# Columns the detectors may look at (never `label` or `attack_applied`).
MODEL_COLUMNS = [
    "radio_connect_requests", "radio_pairing_requests", "radio_commands", "radio_unknown_devices",
    "radio_failed_encryptions", "radio_rejections", "battery_drop", "heart_rate_avg_bpm",
    "heart_rate_min_bpm", "pacing_percent", "lower_rate_changed", "lead_impedance_ohms",
]

# Columns that legitimately change when the clinic changes a setting. After a
# clinic visit the per-patient model re-learns them (see PatientBaseline).
SETTING_DEPENDENT = {"heart_rate_avg_bpm", "heart_rate_min_bpm", "pacing_percent"}

# Smallest spread allowed per column, so a column that is always 0 in
# training does not turn a single harmless event into an "infinite" anomaly.
MIN_SCALE = {
    # Events that should never happen on a normal day: a single one already scores 8.
    "radio_pairing_requests": 0.125, "radio_commands": 0.125, "radio_failed_encryptions": 0.125,
    "radio_rejections": 0.125, "lower_rate_changed": 0.125,
    # Things that do happen now and then: one harmless event stays well below the threshold.
    "radio_connect_requests": 2.0, "radio_unknown_devices": 1.0,
    "battery_drop": 0.1, "heart_rate_avg_bpm": 2.0, "heart_rate_min_bpm": 2.0,
    "pacing_percent": 2.0, "lead_impedance_ohms": 10.0,
}


class RuleDetector:
    """Hand-written rules. Easy to explain, nothing to train, cannot adapt."""

    name = "Rules (MedMon-style)"
    RULES = [
        ("pairing request from an unknown device", lambda r: r["radio_pairing_requests"] > 0),
        ("20+ connection requests in one day", lambda r: r["radio_connect_requests"] >= 20),
        ("encrypted command outside a clinic visit", lambda r: r["radio_commands"] > 0),
        ("failed encryption (possible replay)", lambda r: r["radio_failed_encryptions"] > 0),
        ("setting changed outside a clinic visit", lambda r: r["lower_rate_changed"] == 1),
        # Each reading has about +/-0.3% noise, so a natural day-to-day drop can reach ~0.6%.
        ("battery dropped more than 0.8% in a day", lambda r: r["battery_drop"] > 0.8),
    ]

    def fit(self, rows: list[dict]) -> "RuleDetector":
        """Rules do not learn anything, so there is nothing to do here."""
        return self

    def check(self, row: dict) -> tuple[bool, str]:
        """Returns (alert, reason): which rules fired today, or none."""
        if row["clinic_visit"]:
            return False, "clinic mode"
        fired = [text for text, rule in self.RULES if rule(row)]
        return bool(fired), "; ".join(fired)

    def size_bytes(self) -> int:
        """Rough memory needed on a chip: one threshold per rule."""
        return len(self.RULES) * 4  # one threshold per rule


class PatientBaseline:
    """
    Per-patient anomaly model ("robust z-score").

    fit(): from the patient's training days, keep the median and the spread
    (MAD) of each column. check(): for each column, how many spreads away
    from the median is today? The day's score is the largest of those. If it
    is above `threshold`, alert and name the column. Learning then stops
    ("frozen" after the baseline), so an attacker cannot slowly teach the
    model that attacks are normal.
    """

    name = "Per-patient baseline (AI)"

    RELEARN_DAYS = 14  # after a clinic visit, days used to re-learn setting-dependent columns

    def __init__(self, threshold: float = 6.0):
        """Starts an empty model; `threshold` is how many spreads away counts as abnormal."""
        self.threshold = threshold
        self.center: dict[str, float] = {}
        self.scale: dict[str, float] = {}
        self.masked: set[str] = set()   # columns being re-learned, ignored for now
        self._relearn: list[dict] = []

    def fit(self, rows: list[dict], columns: list[str] | None = None) -> "PatientBaseline":
        """Learns the median and spread of each column from the given days (clinic days are skipped)."""
        days = [r for r in rows if not r["clinic_visit"]]
        for col in columns or MODEL_COLUMNS:
            values = [float(r[col]) for r in days]
            median = statistics.median(values)
            mad = statistics.median(abs(v - median) for v in values) * 1.4826
            self.center[col], self.scale[col] = median, max(mad, MIN_SCALE[col])
        return self

    def observe(self, row: dict) -> None:
        """
        Called once per day, after check(). On a clinic day the doctor may
        have changed a setting, so heart rate and pacing are expected to move:
        the model ignores those columns for RELEARN_DAYS days, then re-learns
        them from those days. Everything else stays frozen.
        """
        if row["clinic_visit"]:
            self.masked, self._relearn = set(SETTING_DEPENDENT), []
        elif self.masked:
            self._relearn.append(row)
            if len(self._relearn) >= self.RELEARN_DAYS:
                self.fit(self._relearn, columns=sorted(SETTING_DEPENDENT))
                self.masked, self._relearn = set(), []

    def score(self, row: dict) -> tuple[float, str]:
        """Returns how unusual today is (the largest distance) and which column caused it."""
        best, column = 0.0, ""
        for col in MODEL_COLUMNS:
            if col in self.masked:
                continue
            z = abs(float(row[col]) - self.center[col]) / self.scale[col]
            if z > best:
                best, column = z, col
        return best, column

    def check(self, row: dict) -> tuple[bool, str]:
        """Returns (alert, reason) for one day."""
        if row["clinic_visit"]:
            return False, "clinic mode"
        score, column = self.score(row)
        if score <= self.threshold:
            return False, f"score {score:.1f}"
        return True, f"{column} is {score:.0f}x its usual spread (usual {self.center[column]:g}, today {row[column]})"

    def size_bytes(self) -> int:
        """Rough memory needed on a chip: two numbers per column."""
        return len(MODEL_COLUMNS) * 2 * 4  # median + spread per column, 4-byte floats


class GlobalForest:
    """Isolation Forest trained on normal days from other patients."""

    name = "Global Isolation Forest (AI)"

    def __init__(self, false_alarm_target: float = 0.01, seed: int = 0):
        """`false_alarm_target` is the share of normal training days allowed above the cutoff."""
        self.false_alarm_target = false_alarm_target
        self.seed = seed
        self.model = None
        self.cutoff = 0.0

    def fit(self, rows: list[dict]) -> "GlobalForest":
        """Trains the Isolation Forest and picks the alarm cutoff from the training scores."""
        from sklearn.ensemble import IsolationForest
        import numpy as np
        # Train on normal, non-clinic days only (the other patients' history is labeled).
        days = [r for r in rows if not r["clinic_visit"] and r.get("label", "normal") == "normal"]
        if not days:
            raise ValueError("GlobalForest needs at least one normal, non-clinic day to train on")
        x = np.array([[float(r[c]) for c in MODEL_COLUMNS] for r in days])
        self.model = IsolationForest(n_estimators=100, random_state=self.seed).fit(x)
        scores = -self.model.score_samples(x)
        self.cutoff = float(np.quantile(scores, 1 - self.false_alarm_target))
        return self

    def check_many(self, rows: list[dict]) -> list[tuple[bool, str]]:
        """Scores many days at once (much faster than one by one)."""
        if not rows:
            return []
        import numpy as np
        scores = -self.model.score_samples(np.array([[float(r[c]) for c in MODEL_COLUMNS] for r in rows]))
        return [(False, "clinic mode") if r["clinic_visit"] else
                (bool(s > self.cutoff), f"isolation score {s:.2f} (cutoff {self.cutoff:.2f})")
                for r, s in zip(rows, scores)]

    def check(self, row: dict) -> tuple[bool, str]:
        """Returns (alert, reason) for one day."""
        return self.check_many([row])[0]

    def size_bytes(self) -> int:
        """Rough memory needed on a chip, from the number of tree nodes."""
        nodes = sum(tree.tree_.node_count for tree in self.model.estimators_)
        return nodes * 16  # feature index + threshold + two child links, roughly


def evaluate(alerts: list[tuple[dict, bool]], labels: list[str]) -> dict:
    """Detection rate per label and false alarms per patient-year on normal days."""
    result = {}
    for label in labels:
        subset = [(r, a) for r, a in alerts if r["label"] == label]
        if not subset:
            continue
        hits = sum(a for _, a in subset)
        entry = {"days": len(subset), "alerts": hits, "percent": round(100 * hits / len(subset), 1)}
        if label != "normal":
            for key, flag in (("near_guardian", 1), ("away_from_guardian", 0)):
                part = [(r, a) for r, a in subset if r["guardian_in_range"] == flag]
                entry[key] = round(100 * sum(a for _, a in part) / len(part), 1) if part else None
        result[label] = entry
    normal = result.get("normal")
    if normal:
        normal["false_alarms_per_patient_year"] = round(normal["alerts"] / normal["days"] * 365, 1)
    return result


BASELINE_DAYS = 60  # each test patient's first days, used to learn their normal


def compare_detectors(rows: list[dict], labels: list[str], baseline_days: int = BASELINE_DAYS) -> dict:
    """
    Runs the three detectors on the same test days and scores them.

    Patients in the first half train the global model. Patients in the
    second half are tested on the days after their baseline period; each
    of them gets a personal model learned from their own baseline days.
    Returns results, model sizes, time per day and every decision.
    """
    import time

    patients = sorted({r["patient"] for r in rows})
    half = patients[len(patients) // 2 - 1] if len(patients) > 1 else patients[0]
    train_rows = [r for r in rows if r["patient"] <= half]
    test_rows = [r for r in rows if r["patient"] > half and r["day"] > baseline_days]
    if len(patients) < 2 or not test_rows:
        raise ValueError(f"need at least 2 patients and more than {baseline_days} days per patient to compare detectors")

    rules = RuleDetector()
    forest = GlobalForest().fit(train_rows)
    baselines = {
        p: PatientBaseline().fit([r for r in rows if r["patient"] == p and r["day"] <= baseline_days])
        for p in sorted({r["patient"] for r in test_rows})
    }

    def run_baselines(days: list[dict]) -> list[tuple[bool, str]]:
        # Days must be in order for each patient: observe() updates the model after clinic visits.
        """Runs each patient's model day by day, letting it re-learn after clinic visits."""
        decisions = []
        for r in days:
            model = baselines[r["patient"]]
            decisions.append(model.check(r))
            model.observe(r)
        return decisions

    runners = {
        RuleDetector.name: (lambda days: [rules.check(r) for r in days], rules.size_bytes()),
        PatientBaseline.name: (run_baselines, PatientBaseline().size_bytes()),
        GlobalForest.name: (forest.check_many, forest.size_bytes()),
    }
    out = {"train_patients": half, "test_rows": len(test_rows), "results": {}, "model_size_bytes": {},
           "microseconds_per_day": {}, "decisions": {}}
    for name, (run, size) in runners.items():
        start = time.perf_counter()
        decisions = list(zip(test_rows, run(test_rows)))
        out["microseconds_per_day"][name] = (time.perf_counter() - start) / max(1, len(test_rows)) * 1e6
        out["results"][name] = evaluate([(r, alert) for r, (alert, _) in decisions], labels)
        out["model_size_bytes"][name] = size
        out["decisions"][name] = decisions
    return out
