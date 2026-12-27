"""One authenticated daily SEC sampling batch. No caller-controlled source or issuer."""

import hmac
import json
import os
import re
import time
import urllib.error
from collections import Counter
from datetime import UTC, datetime
from itertools import zip_longest
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import instance_check, release_check
from .acquire import SelectionError
from .cash_evidence import TAG
from .gateway import HEADERS, contact, polite_open
from .online import analyze
from .recovery_validation import Unavailable, assignment, configured, digest
from .xbrl import SEC_BASE, SecClient

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
LIMIT = 18
CHANNEL = "sec-frames/v1"


class DailySEC(SecClient):
    prospective = True
    channel = CHANNEL

    def __init__(self, identity, deadline):
        self.deadline = deadline
        self.stopped = False
        self.calls = 0
        super().__init__(
            identity, pause_seconds=0.55, max_retries=0, open_url=self.fetch
        )

    def fetch(self, request, timeout):
        remaining = self.deadline - time.monotonic()
        if self.stopped or self.calls >= 120 or remaining < 5:
            self.stopped = True
            raise RuntimeError("SEC batch stopped")
        self.calls += 1
        try:
            return polite_open(request, min(remaining, timeout))
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429) or exc.headers.get("Retry-After"):
                self.stopped = True
            raise


def discover(client, year, seen):
    """Use only membership and public identifiers, never amounts or outcomes."""
    excluded = set(
        json.loads(Path(__file__).with_name("prospect_exclude.json").read_bytes())
    )
    groups = {key: [] for key in ("fixed", "adaptive", "learn")}
    for tag in (TAG, "NetCashProvidedByUsedInOperatingActivities"):
        if tag != TAG and all(len(group) >= LIMIT // 3 for group in groups.values()):
            break
        for y in (year, year - 1):
            frame = f"CY{y}"
            try:
                result = client.get_json(
                    f"{SEC_BASE}/api/xbrl/frames/us-gaap/{tag}/USD/{frame}.json"
                )
            except urllib.error.HTTPError as exc:
                if exc.code == 404 and not client.stopped:
                    continue
                raise
            if (
                result.get("ccp"),
                result.get("tag"),
                result.get("taxonomy"),
                result.get("uom"),
            ) != (frame, tag, "us-gaap", "USD"):
                raise ValueError("Unexpected SEC frame")
            for r in sorted(result["data"], key=lambda r: str(r.get("accn"))):
                cik = client._normalize_cik(r["cik"])
                issuer, acc = digest(cik), r["accn"]
                if (
                    cik in excluded
                    or issuer in seen
                    or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", acc)
                ):
                    continue
                seen.add(issuer)
                arm = assignment(issuer)
                groups[arm].append((tag + "/" + frame, cik, acc, arm))
    ordered = [
        sorted(
            v, key=lambda t: (not t[0].startswith(TAG + "/"), digest(CHANNEL + t[1]))
        )
        for v in groups.values()
    ]
    return [r for row in zip_longest(*ordered) for r in row if r]


def audit(db, client, day, limit):
    with db.db() as q:
        rows = q(
            """SELECT p.certificate,p.packet FROM prospect_input_v1 p
        JOIN recovery_result_v1 r ON r.certificate=p.certificate
        LEFT JOIN prospect_check_v1 c ON p.certificate=c.certificate
        GROUP BY p.certificate,p.packet,r.finished
        HAVING count(c.day)<3 AND (max(c.day) IS NULL OR max(c.day)<?)
        AND count(case when c.status<>'UNAVAILABLE' then 1 end)=0
        ORDER BY count(c.day),r.finished,p.certificate LIMIT ?""",
            (day, limit),
        ).fetchall()
    receipts = Counter()
    for cert, data in rows:
        if client.stopped or client.deadline - time.monotonic() < 12:
            break
        try:
            p = json.loads(data)
            url = instance_check.instance_url(p)
            receipt = instance_check.compare(p, client.get_bytes(url))
        except (OSError, RuntimeError):
            receipt = {"status": "UNAVAILABLE"}
        except (
            ArithmeticError,
            ValueError,
            KeyError,
            TypeError,
            instance_check.ET.ParseError,
        ):
            receipt = {"status": "INCOMPLETE"}
        if (
            receipt["status"] == "CORROBORATED"
            and "capital_expenditure" in p["fields"]
            and not client.stopped
            and client.deadline - time.monotonic() > 25
        ):
            try:
                extra = release_check.check(client, p)
            except Exception:  # noqa: BLE001 - isolate the optional earnings source
                extra = {"status": "UNAVAILABLE"}
            receipt["earnings"] = {"version": release_check.VERSION, **extra}
            if extra["status"] == "DIFFERENCE":
                receipt["status"] = "INCOMPLETE"
        with db.db() as q:
            q(
                "INSERT INTO prospect_check_v1 VALUES (?,?,?,?) ON CONFLICT DO NOTHING",
                (cert, day, receipt["status"], json.dumps(receipt, sort_keys=True)),
            )
        receipts[receipt["status"]] += 1
        if receipt["status"] == "CONFLICT":
            break
    return receipts


def run(db, client, now, revision):
    day = now.date().isoformat()
    with db.db() as q:
        if not q(
            "INSERT INTO prospect_day_v1 VALUES (?,?,?) ON CONFLICT DO NOTHING",
            (day, revision, time.time_ns()),
        ).rowcount:
            return {"status": "ALREADY_CLAIMED"}
        seen = {
            r[0]
            for r in q(
                "SELECT issuer FROM prospect_pick_v1 UNION SELECT issuer FROM recovery_enroll_v1"
            )
        }
    checks = audit(db, client, day, 6)
    report = db.report()
    if report["safety"] != "PENDING" or client.stopped:
        return {
            "status": "BACKOFF" if client.stopped else report["safety"],
            "checks": checks,
        }
    try:
        queue = discover(client, now.year, seen)
    except (OSError, RuntimeError):
        if not client.stopped:
            raise
        return {"status": "BACKOFF", "checks": checks}
    outcomes = Counter()
    for frame, cik, acc, arm in queue[:LIMIT]:
        if (
            client.stopped
            or client.deadline - time.monotonic() < 30
            or checks["CONFLICT"]
            or all(
                report["arms"][k]["remaining_clearances"] == 0
                for k in ("fixed", "adaptive")
            )
        ):
            break
        key = digest(acc)
        with db.db() as q:
            if not q(
                "INSERT INTO prospect_pick_v1 VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                (digest(cik), key, day, frame, arm, time.time_ns()),
            ).rowcount:
                continue
        try:
            result = analyze(client, cik, accession=acc)
            match = (
                result["filing"]["accession"] == acc and result["filing"]["cik"] == cik
            )
            status = "NO_ACTION" if match else "MISMATCH"
            if match and result["filing"].get("acquisition"):
                status = "UNRECORDED"
                with db.db() as q:
                    if q(
                        "SELECT 1 FROM recovery_result_v1 WHERE filing=? AND certificate=?",
                        (key, result["certificate"]["certificate_hash"]),
                    ).fetchone():
                        status = "ENROLLED"
        except SelectionError:
            status = "INELIGIBLE"
        except Unavailable:
            raise
        except Exception:  # noqa: BLE001 - count failures without retaining response bodies
            status = "FAILED"
        with db.db() as q:
            q(
                "INSERT INTO prospect_fetch_v1 VALUES (?,?,?)",
                (key, status, time.time_ns()),
            )
        outcomes[status] += 1
        if status == "ENROLLED":
            checks.update(audit(db, client, day, 1))
        if status == "UNRECORDED" or outcomes["FAILED"] >= 3:
            break
    return {
        "status": "BACKOFF"
        if client.stopped
        else "SUSPENDED"
        if checks["CONFLICT"]
        else "DONE",
        "available": len(queue),
        "outcomes": outcomes,
        "checks": checks,
        "calls": client.calls,
    }


@app.get("/api/prospect")
def daily(request: Request):
    secret = os.getenv("CRON_SECRET", "")
    if (
        len(secret) < 32
        or os.getenv("VERCEL_ENV") != "production"
        or not hmac.compare_digest(
            request.headers.get("authorization", "").encode(),
            ("Bearer " + secret).encode(),
        )
    ):
        return JSONResponse({}, status_code=401, headers=HEADERS)
    try:
        db = configured()
        if not db or db.deployment != "production":
            raise Unavailable()
        client = DailySEC(contact(), time.monotonic() + 142)
        result = run(db, client, datetime.now(UTC), os.environ["VERCEL_GIT_COMMIT_SHA"])
        return JSONResponse(result, headers=HEADERS)
    except Exception:  # noqa: BLE001 - never expose upstream errors or credentials
        return JSONResponse({"status": "UNAVAILABLE"}, status_code=503, headers=HEADERS)
