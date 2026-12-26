"""Learn request ordering only. Authorization and replay never read the history."""

import hashlib
import os
import sqlite3
import threading
from collections import OrderedDict
from contextlib import closing
from dataclasses import asdict, dataclass
from functools import lru_cache

VERSION = "verified-recovery/v1"
LIMIT = 4096


@dataclass(frozen=True)
class Observation:
    success: int
    gain: int
    ms: int

    def __post_init__(self):
        if not all(type(v) is int for v in (self.success, self.gain, self.ms)):
            raise ValueError("Invalid recovery counters")
        if not (0 <= self.gain <= self.success <= 1 and 0 <= self.ms <= 60_000):
            raise ValueError("Invalid recovery observation")


@dataclass(frozen=True)
class Estimate:
    n: int = 0
    verified: int = 0
    improved: int = 0
    cost_ms: int = 0

    def add(self, row):
        return Estimate(
            self.n + 1,
            self.verified + row.success,
            self.improved + row.gain,
            self.cost_ms + min(row.ms, 5000),
        )

    @property
    def score(self):
        # Four prior requests, two useful responses, one decision gain, 500 ms each.
        # Gain is unconditional, so failures already reduce its expected value.
        return round(
            (
                1000 * (self.verified + 2)
                + 4000 * (self.improved + 1)
                - (self.cost_ms + 2000) / 5
            )
            / (self.n + 4),
            6,
        )


class History:
    """Bounded, first observation per filing and action. No request bodies or contacts."""

    def __init__(self, path=None):
        self.path = path
        self.memory = OrderedDict()
        self.lock = threading.Lock()

    def exchange(self, key, scope, observations=()):
        batch = [
            (scope, key, action, o.success, o.gain, o.ms) for action, o in observations
        ]
        with self.lock:
            if not self.path:
                for row in batch:
                    self.memory.setdefault(row[:3], row)
                    if len(self.memory) > LIMIT:
                        self.memory.popitem(last=False)
                return [
                    r[2:] for r in self.memory.values() if r[0] == scope and r[1] != key
                ]
            with closing(sqlite3.connect(self.path, timeout=0.1)) as db, db:
                db.execute("""CREATE TABLE IF NOT EXISTS recovery_v1(
                    scope TEXT, filing TEXT, action TEXT, success INTEGER, gain INTEGER,
                    ms INTEGER, PRIMARY KEY(scope,filing,action))""")
                if batch:
                    db.executemany(
                        "INSERT OR IGNORE INTO recovery_v1 VALUES(?,?,?,?,?,?)", batch
                    )
                    db.execute(
                        """DELETE FROM recovery_v1 WHERE rowid IN
                      (SELECT rowid FROM recovery_v1 ORDER BY rowid DESC LIMIT -1 OFFSET ?)""",
                        (LIMIT,),
                    )
                return db.execute(
                    """SELECT action,success,gain,ms FROM recovery_v1
                        WHERE scope=? AND filing<>? LIMIT ?""",
                    (scope, key, LIMIT),
                ).fetchall()


@lru_cache(maxsize=4)
def history(path):
    return History(path)


class Session:
    """Freeze estimates before a batch, commit feedback only after certificate checks."""

    def __init__(self, store=None):
        self.store = store or history(os.getenv("FINRISK_RECOVERY_DB"))
        self.costs = {}
        self.estimates = {}
        self.key = None

    def start(self, filing, bank):
        self.key = hashlib.sha256(filing["accession"].encode()).hexdigest()
        self.scope = "bank" if bank else "general"
        self.costs.clear()
        estimates = {}
        try:
            for action, success, gain, ms in self.store.exchange(self.key, self.scope):
                estimates[action] = estimates.get(action, Estimate()).add(
                    Observation(success, gain, ms)
                )
        except (sqlite3.Error, TypeError, ValueError, OSError, OverflowError):
            estimates = {}
        self.estimates = estimates

    def rank(self, fields):
        options = {k: self.estimates.get(k, Estimate()) for k in sorted(fields)}
        # Keep the cold-start order until the tied actions have enough support.
        if len(options) < 2 or not any(e.n >= 4 for e in options.values()):
            return {}, {}
        options = {k: e if e.n >= 4 else Estimate() for k, e in options.items()}
        return (
            {k: e.score for k, e in options.items()},
            {
                "version": VERSION,
                "estimates": {k: asdict(e) for k, e in options.items()},
            },
        )

    def finish(self, filing, assessment):
        if not self.costs or not self.key:
            return
        trials = assessment.get("final_sensitivity", {}).get("trials", [])
        clean = not filing["conflicting_facts"] and not assessment.get("contradictions")
        batch = []
        for action in filing.get("acquisition", []):
            field = action["field"]
            if field not in self.costs:
                continue
            ok = action["status"] == "VERIFIED"
            # Count an improvement only if removing verification of this source
            # alone restores REVIEW. Missing/failed trials earn no decision credit.
            matched = [
                t
                for t in trials
                if field in t["inputs"] and t["periods"] == [filing["period"]]
            ]
            gain = (
                ok
                and clean
                and assessment["final_decision"] in ("PASS", "FLAG")
                and len(matched) == 1
                and matched[0].get("final_decision") == "REVIEW"
                and matched[0]["final_decision_impact"] is True
            )
            batch.append((field, Observation(int(ok), int(gain), self.costs[field])))
        try:
            self.store.exchange(self.key, self.scope, batch)
        except (sqlite3.Error, TypeError, ValueError, OSError, OverflowError):
            pass  # A read-only or busy history must not take down the annual report.
