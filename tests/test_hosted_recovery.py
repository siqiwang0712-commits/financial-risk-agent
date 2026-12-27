import copy
import json
import sys
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from finrisk import gateway
from finrisk import recovery_store as store
from finrisk import recovery_validation as rv
from finrisk.recovery_policy import Prospective
from finrisk.screening import COMPONENT_PROOF, filing_checks

from research.annual_panel import extension, targeted


def test_dedicated_hosted_storage_never_uses_project_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://example.invalid/database")
    monkeypatch.delenv("FINRISK_RECOVERY_DSN", raising=False)
    monkeypatch.delenv("FINRISK_RECOVERY_DB", raising=False)
    for stage in ("preview", "production"):
        monkeypatch.setenv("VERCEL_ENV", stage)
        with pytest.raises(rv.Unavailable):
            rv.configured()
    monkeypatch.setenv("FINRISK_RECOVERY_DSN", "postgresql://db.invalid/recovery")
    assert rv.configured().deployment == "production"
    monkeypatch.setenv("FINRISK_RECOVERY_DB", "ambiguous")
    with pytest.raises(rv.Unavailable):
        rv.configured()


@pytest.mark.parametrize(
    "bad",
    [
        "wrong_branch",
        "owner",
        "mutable",
        "can_judge",
        "missing_table",
        "missing_read",
        "no_insert",
        "writer_as_reviewer",
    ],
)
def test_reject_cross_environment_and_excess_privilege(bad):
    def query(sql):
        identity = (
            "preview" if bad == "wrong_branch" else "production",
            rv.PROTOCOL,
            "recovery_owner" if bad == "owner" else "recovery_ingest",
        )
        rows = [(t, bad != "no_insert", bad == "mutable", True) for t in store.WRITABLE]
        if bad != "missing_table":
            rows.append(("recovery_install_v1", False, False, True))
        rows.append(
            ("recovery_review_v1", bad == "can_judge", False, bad != "missing_read")
        )
        return SimpleNamespace(fetchone=lambda: identity, fetchall=lambda: rows)

    with pytest.raises(rv.Unavailable):
        store.validate_connection(
            query, "production", reviewer=bad == "writer_as_reviewer"
        )


def test_installation_and_operator_roles():
    for stage in ("preview", "production"):
        assert stage in store.bootstrap(stage)[-1]
    with pytest.raises(ValueError):
        store.bootstrap("unknown")
    assert "review_v1" not in store.grants()[0]
    for role in ("recovery_ingest", "recovery_reviewer"):

        def query(sql, role=role):
            reader = role == "recovery_reviewer"
            rows = [(k, not reader, False, True) for k in store.WRITABLE]
            rows.extend(
                [
                    ("recovery_review_v1", reader, False, True),
                    ("recovery_install_v1", False, False, True),
                ]
            )
            return SimpleNamespace(
                fetchone=lambda: ("production", rv.PROTOCOL, role),
                fetchall=lambda: rows,
            )

        store.validate_connection(
            query, "production", reviewer=role == "recovery_reviewer"
        )


def test_reconnect_verifies_receipt_before_readiness(monkeypatch):
    calls = []

    @contextmanager
    def db():
        def query(sql, args):
            calls.append((sql, args))
            return SimpleNamespace(fetchone=lambda: (1,))

        yield query

    store._ready.cache_clear()
    monkeypatch.setattr(
        store, "configured", lambda: SimpleNamespace(deployment="preview", db=db)
    )
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "a" * 40)
    client = TestClient(gateway.app)
    assert client.get("/api/online?recovery=1").json() == {"storage": "READY"}
    assert (
        len(calls) == 2
        and calls[0][0].startswith("INSERT")
        and calls[1][0].startswith("SELECT")
    )
    assert calls[0][1] == calls[1][1] == ("a" * 40,)
    assert all("recovery_release_v1" in sql for sql, _ in calls)
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "unknown")
    assert client.get("/api/online?recovery=1").status_code == 503
    store._ready.cache_clear()


def test_database_error_never_logs_dsn_or_secret(monkeypatch, caplog):
    psycopg = pytest.importorskip("psycopg")

    def fail(location, **kwargs):
        assert kwargs["sslmode"] == "verify-full" and kwargs["sslrootcert"]
        raise ValueError("certificate verify failed: " + location)

    monkeypatch.setattr(psycopg, "connect", fail)
    with pytest.raises(rv.Unavailable):
        rv.Journal("private-connection", postgres=True, deployment="preview").report()
    assert "TLS" in caplog.text and "private-connection" not in caplog.text


def test_isolated_review_queue_and_privacy(tmp_path):
    db = rv.Journal(tmp_path / "test.sqlite")
    for i, arm in enumerate(("learn", "adaptive", "fixed")):
        cik = next(
            str(x) for x in range(1000) if rv.assignment(rv.digest(str(x))) == arm
        )
        for j in range(2):
            filing = {
                "cik": cik,
                "accession": f"{i}-{j}",
                "html_sha256": "a" * 64,
                "url": "https://www.sec.gov/Archives/",
                "period": "2025-12-31",
                "query": "private",
                "conflicting_facts": [],
                "acquisition": [
                    {"field": "inventory", "status": "VERIFIED", "api_key": "secret"}
                ],
            }
            session = Prospective(db)
            session.start(filing, False)
            assert session.reserve(["inventory"], "inventory", "inventory", {})
            session.costs["inventory"] = 100
            session.finish(
                filing, {"final_decision": "PASS"}, rv.digest(f"test-{i}-{j}")
            )
    queue = db.review_queue()
    assert [(i["arm"], i["position"]) for i in queue] == [("adaptive", 1), ("fixed", 1)]
    assert len(db.pending()) == 6
    assert "private" not in json.dumps(queue) and "secret" not in json.dumps(queue)
    assert queue[0]["evidence"]["accession"] == "1-0"
    db.adjudicate(queue[0]["certificate"], "SUPPORTED", "external-reference")
    assert len(db.review_queue()) == 1
    report = db.report()["arms"]
    assert report["adaptive"]["remaining_clearances"] == 299
    assert report["adaptive"]["pending_reviews"] == 0
    assert report["fixed"]["pending_reviews"] == 1


def test_packet_transaction_and_first_filing_filter(tmp_path):
    db = rv.Journal(tmp_path / "test.sqlite")
    filing = rv.digest("filing")
    assert db.enroll(filing, "issuer", "general", {"changed_order": False})
    with pytest.raises(rv.Unavailable):
        db.finish(filing, rv.digest("cert"), "PASS", [], packet={"invalid": object()})
    assert db.pending() == []
    db.finish(filing, rv.digest("cert"), "REVIEW", [])
    assert db.review_queue() == []


def test_hosted_operator_requires_a_separate_dsn(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["cli", "--environment", "production", "--queue"])
    monkeypatch.setenv("FINRISK_RECOVERY_DSN", "postgres://writer")
    monkeypatch.delenv("FINRISK_RECOVERY_REVIEW_DSN", raising=False)
    with pytest.raises(SystemExit, match="FINRISK_RECOVERY_REVIEW_DSN"):
        rv.main()


def test_component_bound_cannot_impute_or_ignore_verification():
    row = extension.read("component_inputs.json.gz")[0]

    def debt(q):
        return next(c for c in filing_checks(q, q["annual"]) if c["rule"] == "SOL_002")

    assert debt(row)["status"] == "open"
    row["annual"]["balance_proof"] = COMPONENT_PROOF
    q = debt(row)
    assert (
        q["status"] == "clear"
        and q["basis"] == "upper"
        and "long_term_debt" in q["bound_inputs"]
    )
    for key in q["bound_inputs"]:
        damaged = copy.deepcopy(row)
        for ref in damaged["source_map"][key]:
            ref["verified"] = False
        assert debt(damaged)["status"] == "open"
    assert "total_debt" not in row["current"]
    for amount in (-1, row["current"]["total_liabilities"]):
        damaged = copy.deepcopy(row)
        damaged["current"]["long_term_debt"] = amount
        for ref in damaged["source_map"]["long_term_debt"]:
            ref["value"] = amount
        assert debt(damaged)["status"] == "open"


def test_trial_population_and_conditional_research_stay_separate():
    cases = extension.observations()
    assert [
        sum(r["arm"] == k for r in cases) for k in ("learn", "adaptive", "fixed")
    ] == [78, 31, 36]
    assert sum(bool(r["decision"]) for r in cases) == 199
    assert sum(r["verified"] == "1" for r in cases) == 70
    assert len(targeted.cohort()) == 26
    assert not {r["cik"] for r in targeted.cohort()} & {r["cik"] for r in cases}
    a = extension.read("extension_inputs.json.gz")[0]
    assert "capital_expenditure" not in extension.without_spending(a)["current"]
    assert "capital_expenditure" in a["current"]
