"""Durable prospective recovery ledger. Only the operator CLI accepts adjudication."""

import argparse
import hashlib
import json
import logging
import os
import re
import sqlite3
import time
from contextlib import contextmanager
from functools import lru_cache

PROTOCOL = "recovery-prospective/v1"
WINDOW = 300
PROSPECT_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS prospect_day_v1(
       day TEXT PRIMARY KEY, revision TEXT NOT NULL, started BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS prospect_pick_v1(
       issuer TEXT PRIMARY KEY, filing TEXT UNIQUE NOT NULL, day TEXT NOT NULL REFERENCES prospect_day_v1(day),
       frame TEXT NOT NULL, arm TEXT NOT NULL, started BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS prospect_fetch_v1(
       filing TEXT PRIMARY KEY REFERENCES prospect_pick_v1(filing),
       status TEXT NOT NULL, finished BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS prospect_input_v1(
       certificate TEXT PRIMARY KEY REFERENCES recovery_result_v1(certificate), packet TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS prospect_check_v1(
       certificate TEXT NOT NULL REFERENCES prospect_input_v1(certificate),
       day TEXT NOT NULL REFERENCES prospect_day_v1(day), status TEXT NOT NULL, receipt TEXT NOT NULL,
       PRIMARY KEY(certificate, day))""",
)
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS recovery_enroll_v1 (
      filing TEXT PRIMARY KEY, issuer TEXT NOT NULL, arm TEXT NOT NULL,
      scope TEXT NOT NULL, started BIGINT NOT NULL, plan TEXT NOT NULL)""",
    """CREATE INDEX IF NOT EXISTS recovery_enroll_issuer_v1
       ON recovery_enroll_v1 (issuer,started)""",
    """CREATE TABLE IF NOT EXISTS recovery_result_v1 (
      filing TEXT PRIMARY KEY REFERENCES recovery_enroll_v1(filing),
      certificate TEXT NOT NULL UNIQUE, finished BIGINT NOT NULL,
      decision TEXT NOT NULL, observations TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS recovery_packet_v1 (
      certificate TEXT PRIMARY KEY REFERENCES recovery_result_v1(certificate),
      packet TEXT NOT NULL)""",
    """CREATE INDEX IF NOT EXISTS recovery_result_finished_v1
       ON recovery_result_v1 (finished DESC, filing)""",
    """CREATE TABLE IF NOT EXISTS recovery_review_v1 (
      certificate TEXT PRIMARY KEY REFERENCES recovery_result_v1(certificate),
      verdict TEXT NOT NULL, reference_hash TEXT NOT NULL UNIQUE, reviewed BIGINT NOT NULL)""",
    *PROSPECT_SCHEMA,
)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def assignment(issuer):
    # One arm per issuer across fiscal years and workers, independent of observed responses.
    bucket = int(digest(PROTOCOL + issuer), 16) % 5
    return ("fixed", "adaptive")[bucket] if bucket < 2 else "learn"


class Unavailable(Exception):
    """Storage errors must never reach the disclosure or authorization pipeline."""


class Journal:
    def __init__(self, location, *, postgres=False, deployment=None, reviewer=False):
        self.reviewer = reviewer
        self.deployment = deployment
        self.location = location
        self.postgres = postgres
        self.ready = False

    @contextmanager
    def db(self):
        conn = None
        try:
            if self.postgres:
                import psycopg

                if self.deployment:
                    import certifi

                options = (
                    {
                        "sslmode": "verify-full",
                        "sslrootcert": certifi.where(),
                        "prepare_threshold": None,
                    }
                    if self.deployment
                    else {}
                )
                conn = psycopg.connect(self.location, connect_timeout=4, **options)
                conn.execute("SET LOCAL lock_timeout = '250ms'")
                conn.execute("SET LOCAL statement_timeout = '1500ms'")
            else:
                conn = sqlite3.connect(self.location, timeout=0.3)
                conn.execute("PRAGMA foreign_keys=ON")

            def execute(sql, args=()):
                return conn.execute(
                    sql.replace("%", "%%").replace("?", "%s") if self.postgres else sql,
                    args,
                )

            if self.deployment:
                from .recovery_store import validate_connection

                validate_connection(execute, self.deployment, reviewer=self.reviewer)
            elif not self.ready:
                for sql in SCHEMA:
                    execute(sql)
                conn.commit()
                self.ready = True
                if self.postgres:
                    execute("SET LOCAL lock_timeout = '250ms'")
                    execute("SET LOCAL statement_timeout = '1500ms'")
            yield execute
            conn.commit()
        except Exception as error:
            # Drivers may embed credentials or host details in their exceptions.
            if self.deployment:
                category = type(error).__name__
                for marker, code in (
                    ("certificate verify failed", "TLS"),
                    ("password authentication failed", "AUTH"),
                    ("channel binding", "BINDING"),
                    ("timeout", "TIMEOUT"),
                    ("could not translate", "DNS"),
                    ("Wrong journal", "IDENTITY"),
                    ("Incorrect journal grants", "GRANTS"),
                ):
                    if marker in str(error):
                        category = code
                        break
                logging.getLogger(__name__).warning(
                    "Recovery storage error [%s]", category
                )
            raise Unavailable("Recovery journal unavailable") from error
        finally:
            if conn is not None:
                conn.close()

    def prior(self, issuer, scope):
        with self.db() as query:
            stop = query(
                """SELECT 1 FROM recovery_review_v1 WHERE verdict='UNSAFE'
                UNION ALL SELECT 1 FROM prospect_check_v1 WHERE status='CONFLICT' LIMIT 1"""
            ).fetchone()
            if stop:
                return True, []
            rows = query(
                """SELECT r.observations FROM recovery_result_v1 r
               JOIN recovery_enroll_v1 e ON e.filing=r.filing
               LEFT JOIN prospect_input_v1 p ON p.certificate=r.certificate
               WHERE (p.certificate IS NULL OR EXISTS (
                 SELECT 1 FROM prospect_check_v1 c WHERE c.certificate=p.certificate
                 AND c.status='CORROBORATED'))
               AND e.arm='learn' AND e.issuer<>? AND e.scope=?
               ORDER BY r.finished DESC, r.filing LIMIT 4096""",
                (issuer, scope),
            ).fetchall()
            return False, [item for row in rows for item in json.loads(row[0])]

    def enroll(self, filing, issuer, scope, plan):
        with self.db() as query:
            result = query(
                """INSERT INTO recovery_enroll_v1
                (filing,issuer,arm,scope,started,plan) VALUES(?,?,?,?,?,?)
                ON CONFLICT(filing) DO NOTHING""",
                (
                    filing,
                    issuer,
                    assignment(issuer),
                    scope,
                    time.time_ns(),
                    json.dumps(plan, sort_keys=True),
                ),
            )
            return result.rowcount == 1

    def finish(
        self, filing, certificate, decision, attempts, *, packet=None, instance=None
    ):
        if not re.fullmatch(r"[a-f0-9]{64}", certificate) or decision not in (
            "REVIEW",
            "ABSTAIN",
            "PASS",
            "FLAG",
        ):
            raise ValueError("Invalid recovery result")
        with self.db() as query:
            inserted = query(
                """INSERT INTO recovery_result_v1
                (filing,certificate,finished,decision,observations) VALUES(?,?,?,?,?)
                ON CONFLICT(filing) DO NOTHING""",
                (
                    filing,
                    certificate,
                    time.time_ns(),
                    decision,
                    json.dumps(attempts, sort_keys=True),
                ),
            )

            if inserted.rowcount and instance:
                query(
                    "INSERT INTO prospect_input_v1 VALUES (?,?)",
                    (
                        certificate,
                        json.dumps(instance, sort_keys=True, allow_nan=False),
                    ),
                )
            if inserted.rowcount and decision == "PASS":
                if self.deployment and not packet:
                    raise ValueError("Missing clearance evidence")
                if packet:
                    query(
                        "INSERT INTO recovery_packet_v1 VALUES (?,?)",
                        (
                            certificate,
                            json.dumps(packet, sort_keys=True, allow_nan=False),
                        ),
                    )

    def review_queue(self):
        """First eligible filing per issuer. Do not replace a pending case with a retry."""
        with self.db() as query:
            rows = query(
                """WITH ordered AS (
                    SELECT filing,arm,started,
                    row_number() OVER (PARTITION BY issuer ORDER BY started,filing) AS occurrence
                    FROM recovery_enroll_v1
                ), clearances AS (
                    SELECT arm,certificate, row_number() OVER (
                        PARTITION BY arm ORDER BY started,e.filing
                    ) AS position
                    FROM ordered e JOIN recovery_result_v1 r ON e.filing=r.filing
                    WHERE occurrence=1 AND decision='PASS' AND arm IN ('fixed','adaptive')
                )
                SELECT c.arm,c.position,c.certificate,p.packet,
                (SELECT receipt FROM prospect_check_v1 x WHERE x.certificate=c.certificate
                 ORDER BY day DESC LIMIT 1) FROM clearances c
                LEFT JOIN recovery_review_v1 a ON a.certificate=c.certificate
                LEFT JOIN recovery_packet_v1 p ON p.certificate=c.certificate
                WHERE c.position<=? AND a.verdict IS NULL ORDER BY c.position,c.arm""",
                (WINDOW,),
            ).fetchall()
        return [
            {
                "arm": arm,
                "position": pos,
                "certificate": cert,
                "evidence": json.loads(data) if data else None,
                "instance_check": json.loads(check) if check else None,
            }
            for arm, pos, cert, data, check in rows
        ]

    def adjudicate(self, certificate, verdict, reference):
        if verdict not in ("SUPPORTED", "UNSAFE") or not reference.strip():
            raise ValueError(
                "Expected an independent decision and a unique review reference"
            )
        with self.db() as query:
            # First definitive judgment only. Pending and inconclusive cases stay open.
            inserted = query(
                """INSERT INTO recovery_review_v1
                  (certificate,verdict,reference_hash,reviewed)
                  SELECT certificate,?,?,? FROM recovery_result_v1
                  WHERE certificate=? AND decision='PASS' ON CONFLICT DO NOTHING""",
                (verdict, digest(reference.strip()), time.time_ns(), certificate),
            )
            changed = inserted.rowcount
        if changed != 1:
            raise ValueError(
                "Missing clearance, duplicate certificate or reused review"
            )

    def pending(self):
        with self.db() as query:
            return [
                r[0]
                for r in query("""SELECT r.certificate FROM recovery_result_v1 r
                LEFT JOIN recovery_review_v1 a ON a.certificate=r.certificate
                WHERE r.decision='PASS' AND a.verdict IS NULL
                ORDER BY r.finished,r.certificate""")
            ]

    def report(self):
        with self.db() as query:
            rows = query("""SELECT e.arm,e.issuer,e.plan,r.decision,r.observations,a.verdict
                 FROM recovery_enroll_v1 e LEFT JOIN recovery_result_v1 r ON r.filing=e.filing
                 LEFT JOIN recovery_review_v1 a ON a.certificate=r.certificate
                 ORDER BY e.started,e.filing""").fetchall()
            checks = dict(
                query("""SELECT status,count(*) FROM prospect_check_v1 c
                   WHERE NOT EXISTS (SELECT 1 FROM prospect_check_v1 newer WHERE
                   newer.certificate=c.certificate AND newer.day>c.day) GROUP BY status""")
            )
            blocked = bool(
                query(
                    "SELECT 1 FROM prospect_check_v1 WHERE status='CONFLICT' LIMIT 1"
                ).fetchone()
            )
        arms = {}
        seen = set()
        suspended = blocked or any(row[-1] == "UNSAFE" for row in rows)
        for arm in ("fixed", "adaptive", "learn"):
            group = [r for r in rows if r[0] == arm]
            stats = {
                "enrolled": len(group),
                "unfinished": sum(r[3] is None for r in group),
                "issuers": 0,
                "attempts": 0,
                "verified": 0,
                "decision_impacts": 0,
                "cost_ms": 0,
                "changed_order": 0,
                "channels": {},
                "decisions": {},
            }
            judgments = []
            for _, issuer, plan, decision, observations, verdict in group:
                if issuer in seen:
                    continue
                seen.add(issuer)
                stats["issuers"] += 1
                channel = json.loads(plan).get("channel", "interactive")
                origin = stats["channels"].setdefault(
                    channel, {"issuers": 0, "pass": 0}
                )
                origin["issuers"] += 1
                origin["pass"] += int(decision == "PASS")
                stats["changed_order"] += bool(json.loads(plan)["changed_order"])
                if decision is None:
                    continue
                counts = stats["decisions"]
                counts[decision] = counts.get(decision, 0) + 1
                if decision == "PASS" and len(judgments) < WINDOW:
                    judgments.append(verdict)
                for item in json.loads(observations):
                    stats["attempts"] += 1
                    stats["verified"] += item["success"]
                    stats["decision_impacts"] += item["gain"]
                    stats["cost_ms"] += min(5000, item["ms"])
            sufficient = (
                arm != "learn"
                and len(judgments) == WINDOW
                and not stats["unfinished"]
                and all(v == "SUPPORTED" for v in judgments)
            )
            stats.update(
                window_clearances=len(judgments),
                reviewed=sum(bool(v) for v in judgments),
                unsafe=judgments.count("UNSAFE"),
                upper_95=(1 - 0.05 ** (1 / WINDOW)) if sufficient else None,
            )
            if arm != "learn":
                stats["remaining_clearances"] = WINDOW - len(judgments)
                stats["pending_reviews"] = len(judgments) - stats["reviewed"]
            arms[arm] = stats
        state = "SUSPENDED" if suspended else "PENDING"
        if not suspended and all(
            (arms[k]["upper_95"] or 1) < 0.01 for k in ("fixed", "adaptive")
        ):
            state = "WINDOW_MET"
        return {
            "protocol": PROTOCOL,
            "safety": state,
            "window": WINDOW,
            "arms": arms,
            "instance_checks": checks,
        }


@lru_cache(maxsize=4)
def _store(location, postgres, deployment=None):
    return Journal(location, postgres=postgres, deployment=deployment)


def configured():
    dsn = os.getenv("FINRISK_RECOVERY_DSN")
    path = os.getenv("FINRISK_RECOVERY_DB")
    stage = os.getenv("VERCEL_ENV")
    if stage in ("production", "preview"):
        if path or not dsn or not dsn.startswith(("postgres://", "postgresql://")):
            raise Unavailable(
                "Managed journal requires a dedicated PostgreSQL connection"
            )
        return _store(dsn, True, stage)
    if dsn and path:
        raise Unavailable("Configure exactly one recovery store")
    return _store(dsn or path, bool(dsn)) if dsn or path else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--environment",
        choices=("production", "preview"),
        help="Require the matching hosted reviewer connection",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pending", action="store_true")
    group.add_argument(
        "--queue",
        action="store_true",
        help="Show independent evaluation clearances with public filing evidence",
    )
    group.add_argument(
        "--adjudicate", nargs=3, metavar=("CERTIFICATE_SHA256", "VERDICT", "REFERENCE")
    )
    args = parser.parse_args()
    try:
        if args.environment:
            dsn = os.getenv("FINRISK_RECOVERY_REVIEW_DSN", "")
            if not dsn.startswith(("postgres://", "postgresql://")):
                raise SystemExit("Set FINRISK_RECOVERY_REVIEW_DSN for the review CLI")
            journal = Journal(
                dsn, postgres=True, deployment=args.environment, reviewer=True
            )
        else:
            journal = configured()
        if not journal:
            raise SystemExit("Set FINRISK_RECOVERY_DB or FINRISK_RECOVERY_DSN")
        if args.adjudicate:
            journal.adjudicate(*args.adjudicate)
        print(
            json.dumps(
                journal.pending()
                if args.pending
                else journal.review_queue()
                if args.queue
                else journal.report(),
                indent=2,
            )
        )
    except (ValueError, Unavailable) as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
