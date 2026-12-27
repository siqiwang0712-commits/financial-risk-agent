"""Learn request ordering only. Authorization and replay never read the history."""

import hashlib
import os
import sqlite3
import threading
from collections import OrderedDict
from contextlib import closing
from dataclasses import asdict, dataclass
from functools import lru_cache

from . import recovery_validation as validation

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

    def rank(self, fields, *, statement=False):
        from .cash_evidence import FIELD
        from .cash_evidence import VERSION as CASH

        options = {
            k: self.estimates.get(CASH if statement and k == FIELD else k, Estimate())
            for k in sorted(fields)
        }
        if statement and any(e.n < 4 for e in options.values()):
            return {}, {}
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

    def reserve(self, options, default, chosen, policy):
        return True

    def finish(self, filing, assessment, certificate=None):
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
            # alone restores REVIEW or ABSTAIN. Missing/failed trials earn no decision credit.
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
                and matched[0].get("final_decision") in ("REVIEW", "ABSTAIN")
                and matched[0]["final_decision_impact"] is True
            )
            batch.append(
                (
                    field,
                    action.get("method", "concept"),
                    Observation(int(ok), int(gain), self.costs[field]),
                )
            )
        self.save(batch, assessment["final_decision"], certificate)

    def save(self, batch, decision, certificate):
        try:
            self.store.exchange(
                self.key,
                self.scope,
                [
                    (key if method == "concept" else method, obs)
                    for key, method, obs in batch
                ],
            )
        except (sqlite3.Error, TypeError, ValueError, OSError, OverflowError):
            pass  # A read-only or busy history must not take down the annual report.


class Prospective(Session):
    """Assign the issuer and freeze the ranking before the first supplemental fetch."""

    def __init__(self, journal, *, read_only=False, channel="interactive"):
        self.channel = channel
        super().__init__(History())
        self.journal = journal
        self.read_only = read_only
        self.suspended = True
        self.enrolled = False

    def start(self, filing, bank):
        self.key = validation.digest(filing["accession"])
        self.issuer = validation.digest(filing["cik"])
        self.scope = "bank" if bank else "general"
        self.arm = validation.assignment(self.issuer)
        self.enrolled = False
        self.costs.clear()
        self.estimates = {}
        self.suspended = True
        if self.journal is None:
            return
        try:
            suspended, rows = self.journal.prior(self.issuer, self.scope)
            estimates = {}
            for row in rows:
                key = row["field"] if row["method"] == "concept" else row["method"]
                obs = Observation(row["success"], row["gain"], row["ms"])
                estimates[key] = estimates.get(key, Estimate()).add(obs)
            if self.arm != "fixed" and not suspended:
                self.estimates = estimates
            self.suspended = suspended
        except (validation.Unavailable, TypeError, ValueError, KeyError):
            pass

    def reserve(self, options, default, chosen, policy):
        if self.suspended:
            return False
        if self.costs or self.read_only:
            return True
        plan = {
            "candidates": sorted(options),
            "fixed": default,
            "selected": chosen,
            "changed_order": default != chosen,
            "policy": policy,
            "protocol": validation.PROTOCOL,
            "channel": self.channel,
        }
        try:
            self.enrolled = self.journal.enroll(self.key, self.issuer, self.scope, plan)
            return True
        except validation.Unavailable:
            self.estimates = {}
            self.suspended = True
            return False

    def finish(self, filing, assessment, certificate=None):
        if not self.enrolled or not certificate or self.read_only:
            return
        # Keep only public source locators for independent review. Never retain
        # user queries, disclosure text, keys or the narrative provider response.
        from .instance_check import packet

        self.instance = packet(filing)
        self.packet = None
        if assessment.get("final_decision") == "PASS" and filing.get("html_sha256"):
            self.packet = {
                k: filing.get(k)
                for k in (
                    "cik",
                    "accession",
                    "period",
                    "filed",
                    "url",
                    "html_sha256",
                    "snapshot",
                    "balance_proof",
                    "liquidity_proof",
                )
            }
            self.packet["evidence"] = [
                {
                    k: a[k]
                    for k in (
                        "field",
                        "method",
                        "status",
                        "url",
                        "statement",
                        "amount",
                        "label",
                        "summary_sha256",
                        "statement_sha256",
                        "context",
                    )
                    if k in a
                }
                for a in filing.get("acquisition", [])
            ]
        super().finish(filing, assessment, certificate)

    def save(self, batch, decision, certificate):
        observations = [
            {"field": field, "method": method, **asdict(obs)}
            for field, method, obs in batch
        ]
        try:
            self.journal.finish(
                self.key,
                certificate,
                decision,
                observations,
                packet=self.packet,
                instance=self.instance,
            )
        except validation.Unavailable:
            pass  # Leave the existing reservation visibly unfinished.


def online_session(client, *, read_only):
    from .xbrl import SecClient

    if not isinstance(client, SecClient):
        return None
    if type(client) is SecClient or getattr(client, "prospective", False):
        try:
            journal = validation.configured()
        except validation.Unavailable:
            return Prospective(None, read_only=read_only)
        if journal:
            return Prospective(
                journal,
                read_only=read_only,
                channel=getattr(client, "channel", "interactive"),
            )
    return Session()
