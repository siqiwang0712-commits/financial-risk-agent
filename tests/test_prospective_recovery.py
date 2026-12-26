import gzip
import json
import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from finrisk import cash_evidence as cash
from finrisk import recovery_validation as rv
from finrisk.recovery_policy import Prospective, online_session
from finrisk.xbrl import SecClient

from research.annual_panel import pilot, primary, residual

PLAN = {"changed_order": False}
OBS = {"method": "concept", "field": "inventory", "success": 1, "gain": 1, "ms": 125}
SUMMARY = b"<FilingSummary><MyReports><Report><ShortName>Consolidated Statements of Cash Flows</ShortName><MenuCategory>Statements</MenuCategory><HtmlFileName>R5.htm</HtmlFileName></Report></MyReports></FilingSummary>"
TABLE = b"""<table class="report"><tr><th>Consolidated Statements of Cash Flows - USD ($)<br> $ in Thousands</th>
<th>12 Months Ended</th></tr><tr><th>Dec. 31, 2025</th></tr>
<tr><td><a onclick="Show.showAR( this, 'defref_us-gaap_PaymentsToAcquireProductiveAssets', window );">Capital expenditures</a></td>
<td>(20,000)</td></tr></table>"""


def issuer(arm, n=0):
    return next(
        str(i).zfill(10)
        for i in range(n * 100, n * 100 + 100)
        if rv.assignment(rv.digest(str(i).zfill(10))) == arm
    )


def add(journal, arm, n, *, obs=OBS, company=None):
    ref = rv.digest(f"{arm}-{n}")
    key = rv.digest(ref)
    assert journal.enroll(key, rv.digest(company or issuer(arm, n)), "general", PLAN)
    journal.finish(key, ref, "PASS", [obs])
    return ref


@pytest.fixture(params=["sqlite", "postgres"])
def journal_location(request, tmp_path):
    if request.param == "sqlite":
        yield tmp_path / "local.db", "sqlite"
        return
    if not os.getenv("DATABASE_URL"):
        pytest.skip("PostgreSQL integration requires DATABASE_URL")

    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    # Every connection, including the simulated restart, must use the same
    # isolated schema. Never write synthetic judgments to an existing journal.
    dsn = os.environ["DATABASE_URL"]
    name = "test_recovery_" + uuid4().hex
    schema = sql.Identifier(name)
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            yield make_conninfo(dsn, options=f"-c search_path={name}"), "postgres"
        finally:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


def test_ledger_is_durable_isolated_and_cannot_self_adjudicate(journal_location):
    loc, driver = journal_location
    journal = rv.Journal(loc, postgres=driver == "postgres")
    a = add(journal, "learn", 1)
    b = add(journal, "adaptive", 2, obs={**OBS, "ms": 300})
    c = add(journal, "fixed", 3, obs={**OBS, "success": 0, "gain": 0})
    again = rv.Journal(loc, postgres=driver == "postgres")
    assert set(again.pending()) == {a, b, c}
    assert again.prior("unseen", "general") == (False, [OBS])
    assert again.prior(rv.digest(issuer("learn", 1)), "general") == (False, [])
    assert again.prior("unseen", "bank") == (False, [])
    assert again.report()["safety"] == "PENDING"
    again.adjudicate(b, "SUPPORTED", "independent review")
    with pytest.raises(ValueError):
        again.adjudicate(b, "UNSAFE", "replacement")
    with pytest.raises(ValueError):
        again.adjudicate(c, "SUPPORTED", "independent review")
    with pytest.raises(ValueError):
        again.adjudicate("unknown", "SUPPORTED", "unmatched")
    again.adjudicate(c, "UNSAFE", "incident record")
    assert journal.report()["safety"] == "SUSPENDED"
    assert journal.prior("unseen", "general") == (True, [])
    assert journal.pending() == [a]


def test_first_enrollment_survives_races_and_interruption(tmp_path):
    db = rv.Journal(tmp_path / "history")
    db.report()
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(
            pool.map(
                lambda _: db.enroll("filing", "issuer", "general", PLAN), range(10)
            )
        )
    assert sum(results) == 1
    stats = db.report()["arms"][rv.assignment("issuer")]
    assert stats["unfinished"] == 1 and stats["attempts"] == 0
    db.finish("filing", rv.digest("first"), "ABSTAIN", [OBS])
    db.finish("filing", rv.digest("second"), "PASS", [OBS])
    assert not db.pending()
    assert db.report()["arms"][rv.assignment("issuer")]["decisions"] == {"ABSTAIN": 1}


def test_fixed_window_and_no_repeated_issuer_credit(tmp_path):
    db = rv.Journal(tmp_path / "history")
    # Insert the predeclared window in one transaction for a fast boundary test.
    with db.db() as query:
        for arm in ("fixed", "adaptive"):
            for i in range(rv.WINDOW):
                key = rv.digest(arm + str(i))
                query(
                    "INSERT INTO recovery_enroll_v1 VALUES(?,?,?,?,?,?)",
                    (
                        key,
                        rv.digest(issuer(arm, i)),
                        arm,
                        "general",
                        i,
                        json.dumps(PLAN),
                    ),
                )
                query(
                    "INSERT INTO recovery_result_v1 VALUES(?,?,?,?,?)",
                    (key, key, i, "PASS", json.dumps([OBS])),
                )
                if arm == "adaptive" and i == rv.WINDOW - 1:
                    final = key
                else:
                    query(
                        "INSERT INTO recovery_review_v1 VALUES(?,?,?,?)",
                        (key, "SUPPORTED", rv.digest(key), i),
                    )
    ref = add(db, "adaptive", rv.WINDOW + 10, company=issuer("adaptive", 0))
    db.adjudicate(ref, "SUPPORTED", "duplicate issuer")
    assert db.report()["safety"] == "PENDING"
    db.adjudicate(final, "SUPPORTED", "final required clearance")
    r = db.report()
    assert r["safety"] == "WINDOW_MET" and r["arms"]["fixed"]["upper_95"] < 0.01
    assert r["arms"]["adaptive"]["issuers"] == 300


def test_feedback_isolation_and_freeze(tmp_path, monkeypatch):
    path = tmp_path / "history.db"
    monkeypatch.setenv("FINRISK_RECOVERY_DB", str(path))
    db = rv.configured()
    for i in range(4):
        add(db, "learn", i)
        add(
            db,
            "learn",
            i + 5,
            obs={**OBS, "method": cash.VERSION, "field": cash.FIELD, "gain": 0},
        )
    client = SecClient("Test test@example.org")
    s = online_session(client, read_only=False)
    filing = {
        "cik": issuer("adaptive"),
        "accession": "secret-acc",
        "conflicting_facts": [],
        "period": "2025-12-31",
        "acquisition": [{"field": "inventory", "status": "VERIFIED"}],
    }
    s.start(filing, False)
    scores, policy = s.rank(["inventory", cash.FIELD], statement=True)
    assert scores["inventory"] > scores[cash.FIELD] and s.estimates[cash.VERSION].n == 4
    assert s.reserve(scores, cash.FIELD, "inventory", policy)
    assert db.report()["arms"]["adaptive"]["unfinished"] == 1
    s.costs["inventory"] = 123
    s.finish(
        filing,
        {
            "final_decision": "PASS",
            "final_sensitivity": {
                "trials": [
                    {
                        "inputs": ["inventory"],
                        "periods": [filing["period"]],
                        "final_decision": "ABSTAIN",
                        "final_decision_impact": True,
                    }
                ]
            },
        },
        rv.digest("certificate"),
    )
    assert db.report()["arms"]["adaptive"]["decision_impacts"] == 1
    assert db.report()["arms"]["adaptive"]["changed_order"] == 1
    assert (
        b"secret-acc" not in path.read_bytes()
        and b"test@example" not in path.read_bytes()
    )
    s.start({**filing, "cik": issuer("fixed")}, False)
    assert not s.estimates
    db.adjudicate(rv.digest("certificate"), "UNSAFE", "review 1")
    s.start(filing, False)
    assert s.suspended and not s.reserve([], None, None, {})
    monkeypatch.setenv("FINRISK_RECOVERY_DSN", "disabled")
    s = online_session(client, read_only=False)
    s.start(filing, False)
    assert s.suspended


def test_journal_errors_preserve_cold_order(tmp_path):
    s = Prospective(rv.Journal(tmp_path))
    s.start({"accession": "x", "cik": "1"}, False)
    assert s.suspended and s.rank(["inventory", "revenue"]) == ({}, {})


def facts():
    filing = {
        "accession": "0000000001-26-123456",
        "filed": "2026-03-01",
        "period": "2025-12-31",
        "form": "10-K",
    }
    ocf = SimpleNamespace(
        line_item="operating_cash_flow",
        value=22000000,
        period_start="2025-01-01",
        restated=False,
        concept=primary.OCF,
    )
    row = {
        "accn": filing["accession"],
        "filed": filing["filed"],
        "end": filing["period"],
        "start": ocf.period_start,
        "form": "10-K",
        "fp": "FY",
        "val": 20000000,
    }
    gaap = {cash.TAG: {"units": {"USD": [row]}}}
    idx = {
        ("us-gaap:" + k, "USD", ocf.period_start, filing["period"]): [
            (Decimal(v), "c1", "-3")
        ]
        for k, v in ((primary.OCF, ocf.value), (cash.TAG, row["val"]))
    }
    return filing, [(ocf, {Decimal(ocf.value)})], idx, gaap


@pytest.mark.parametrize(
    "mode",
    [
        "verified",
        "mixed",
        "positive",
        "currency",
        "year",
        "scope",
        "scale",
        "duplicate",
        "unavailable",
        "encoding",
        "path",
        "invalid",
    ],
)
def test_statement_recovery_requires_all_three_sources(mode):
    filing, values, idx, gaap = facts()
    urls = []

    def fetch(url):
        urls.append(url)
        if mode == "unavailable":
            raise TimeoutError
        if url.endswith("xml"):
            if mode == "encoding":
                return b'<?xml version="1.0" encoding="unknown-format"?>' + SUMMARY
            return (
                SUMMARY.replace(b"R5.htm", b"../R5.htm") if mode == "path" else SUMMARY
            )
        raw = TABLE
        for key, old, new in (
            ("mixed", b"Capital expenditures", b"Equipment and software"),
            ("positive", b"(20,000)", b"20,000"),
            ("currency", b"USD", b"EUR"),
            ("year", b"2025", b"2024"),
            ("scope", b"12 Months", b"3 Months"),
            ("scale", b"Thousands", b"Millions"),
            ("invalid", b"</tr>", b""),
        ):
            if mode == key:
                raw = raw.replace(old, new)
        return raw * 2 if mode == "duplicate" else raw

    action = cash.recover(
        SimpleNamespace(get_bytes=fetch), "0000000001", filing, values, idx, gaap, None
    )[0]
    assert len(urls) <= 2 and all(
        u.startswith("https://www.sec.gov/Archives/edgar/data/1/") for u in urls
    )
    assert (len(values) == 2) == (mode == "verified")
    assert action["status"] == (
        "VERIFIED"
        if mode == "verified"
        else "MISMATCH"
        if mode == "scale"
        else "UNAVAILABLE"
    )
    if mode == "verified":
        assert values[-1][0].value == 20000000 and action["context"] == "c1"


@pytest.mark.parametrize(
    "key,value",
    [
        ("end", "2024-12-31"),
        ("start", "2025-01-02"),
        ("val", -20000000),
        ("dimensions", ["member"]),
        ("form", "10-Q"),
        ("accn", "other"),
    ],
)
def test_alternative_concept_cannot_override_or_mix_periods(key, value):
    report, values, idx, g = facts()
    assert cash.eligible(g, report, values, idx)
    g[cash.TAG]["units"]["USD"][0][key] = value
    assert not cash.eligible(g, report, values, idx)


def test_frozen_pilot_and_residual_cases():
    rows = list(pilot.pairs())
    assert len(rows) == 85
    assert sum(r["action"] is not None for r, _, _ in rows[:42]) == 34
    assert (
        sum(
            r["action"] is not None and r["action"]["status"] == "VERIFIED"
            for r, _, _ in rows[:42]
        )
        == 13
    )
    assert pilot.compare(*rows[1])["withdrawn"] == "REVIEW"
    lines = json.loads(gzip.decompress(residual.FILE.read_bytes()))
    assert (
        residual.output(primary.read(), lines)
        == (primary.ROOT / "residual.csv").read_text()
    )
    assert len(residual.rows()) == 31
    assert (primary.ROOT / "residual.csv").read_text().count(",NON_EVENT,") == 5


def test_learned_statement_must_beat_equally_useful_single_concept(tmp_path):
    from finrisk.acquire import recover_checks

    db = rv.Journal(tmp_path / "adaptive")
    for i in range(4):
        add(db, "learn", i, obs={**OBS, "method": cash.VERSION, "field": cash.FIELD})
        add(db, "learn", i + 5, obs={**OBS, "success": 0, "gain": 0})
    filing, values, idx, g = facts()
    for key, amount in (("current_assets", 500), ("current_liabilities", 120)):
        values.append((SimpleNamespace(line_item=key, value=amount), {Decimal(amount)}))
    idx[("us-gaap:InventoryNet", "USD", None, filing["period"])] = [
        (Decimal(1), "inv", "0")
    ]
    calls = []

    def fetch(url):
        calls.append(url)
        return SUMMARY if url.endswith(".xml") else TABLE

    def company(url):
        calls.append(url)
        raise TimeoutError

    client = SimpleNamespace(get_bytes=fetch, get_json=company)
    fixed = recover_checks(
        client,
        issuer("fixed"),
        filing,
        list(values),
        idx,
        False,
        Prospective(db),
        cash_source=g,
    )
    assert fixed[0]["field"] == "inventory" and len(calls) == 1
    calls.clear()
    learned = recover_checks(
        client,
        issuer("adaptive"),
        {**filing, "accession": filing["accession"]},
        list(values),
        idx,
        False,
        Prospective(db, read_only=True),
        cash_source=g,
    )
    assert learned[0]["method"] == cash.VERSION and len(calls) == 2
    assert learned[0]["policy"]["estimates"][cash.FIELD]["n"] == 4
