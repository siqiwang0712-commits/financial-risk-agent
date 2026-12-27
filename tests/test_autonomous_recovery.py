import copy
import time
import urllib.error
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from finrisk import instance_check as ic
from finrisk import prospect as job
from finrisk import recovery_validation as rv
from finrisk.screening import LIQUIDITY_PROOF, filing_checks

from research.annual_panel.extension import read

ACC = "0000000001-26-000001"
CIK = "0000000001"
URL = "https://www.sec.gov/Archives/edgar/data/1/000000000126000001/test.htm"
PACKET = {
    "cik": CIK,
    "url": URL,
    "accession": ACC,
    "period": "2025-12-31",
    "fields": {"cash": "CashAndCashEquivalentsAtCarryingValue"},
    "facts": [
        {
            "item": "cash",
            "amount": 123,
            "start": None,
            "concept": "us-gaap:CashAndCashEquivalentsAtCarryingValue",
        }
    ],
}
NOW = datetime(2026, 4, 1, tzinfo=UTC)
CLIENT_KEY = "a" * 36


def instance(*numbers):
    nodes = "".join(
        f'<g:CashAndCashEquivalentsAtCarryingValue contextRef="c" unitRef="u" decimals="{d}">{v}</g:CashAndCashEquivalentsAtCarryingValue>'
        for v, d in numbers
    )
    return f"""<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:g="http://fasb.org/us-gaap/2025"
        xmlns:iso4217="http://www.xbrl.org/2003/iso4217">
        <context id="c"><entity><identifier scheme="http://www.sec.gov/CIK">{CIK}</identifier></entity>
        <period><instant>2025-12-31</instant></period></context>
        <unit id="u"><measure>iso4217:USD</measure></unit>{nodes}</xbrl>""".encode()


def test_instance_match_boundaries_and_source_binding():
    assert ic.instance_url(PACKET) == URL[:-4] + "_htm.xml"
    for url in (
        URL + "?p=1",
        URL.replace("/1/", "/2/"),
        URL.replace("test", "../test"),
        "https://example.org/test.htm",
    ):
        with pytest.raises(ValueError):
            ic.instance_url({**PACKET, "url": url})
    raw = instance((123, 0), (120, -1))
    assert ic.compare(PACKET, raw)["rounded"] == ["cash"]
    for altered in (
        raw.replace(b"USD", b"CAD"),
        raw.replace(b"2025-12", b"2024-12"),
        raw.replace(CIK.encode(), b"0000000002"),
        raw.replace(b"</entity>", b"<segment/></entity>"),
        raw.replace(b"fasb.org", b"example.org"),
    ):
        assert ic.compare(PACKET, altered)["status"] == "INCOMPLETE"
    for bad in (
        instance((120, -1)),
        instance((123, 0), (120, 0)),
        instance((123, 0), (130, -1)),
    ):
        assert ic.compare(PACKET, bad)["status"] == "CONFLICT"
    for bad in (
        b"<!DOCTYPE xml>" + raw,
        raw.replace(b"</xbrl>", b'<context id="c"/></xbrl>'),
    ):
        with pytest.raises(ValueError):
            ic.compare(PACKET, bad)


def test_production_only_constant_credential(monkeypatch):
    api = TestClient(job.app)
    monkeypatch.setenv("CRON_SECRET", CLIENT_KEY)
    headers = {"Authorization": "Bearer " + CLIENT_KEY}
    monkeypatch.setenv("VERCEL_ENV", "preview")
    assert api.get("/api/prospect", headers=headers).status_code == 401
    monkeypatch.setenv("VERCEL_ENV", "production")
    assert api.get("/api/prospect?key=" + CLIENT_KEY).status_code == 401
    monkeypatch.setattr(job, "configured", lambda: None)
    assert api.get("/api/prospect", headers=headers).status_code == 503
    monkeypatch.setenv("FINRISK_SEC_USER_AGENT", "tests test@example.com")
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "a" * 40)
    monkeypatch.setattr(
        job, "configured", lambda: SimpleNamespace(deployment="production")
    )
    monkeypatch.setattr(job, "run", lambda *args: {"status": "DONE"})
    r = api.get("/api/prospect", headers=headers)
    assert r.json() == {"status": "DONE"} and "no-store" in r.headers["cache-control"]


def client():
    return job.DailySEC("test test@example.com", time.monotonic() + 130)


@pytest.mark.parametrize("status", [403, 429])
def test_stop_on_sec_backoff(monkeypatch, status):
    def reject(*args):
        raise urllib.error.HTTPError(URL, status, "", {}, None)

    monkeypatch.setattr(job, "polite_open", reject)
    c = client()
    with pytest.raises(urllib.error.HTTPError):
        c.fetch(None, 8)
    with pytest.raises(RuntimeError):
        c.fetch(None, 8)
    assert c.calls == 1


def test_candidates_ignore_response_order_and_amounts(monkeypatch):
    c = client()
    rows = [{"cik": i, "accn": f"{i:010d}-26-000001", "val": i} for i in range(1, 100)]
    monkeypatch.setattr(
        c,
        "get_json",
        lambda url: {
            "taxonomy": "us-gaap",
            "uom": "USD",
            "ccp": url[-11:-5],
            "tag": job.TAG,
            "data": rows,
        },
    )
    a = job.discover(c, 2026, {rv.digest(CIK)})
    rows.reverse()
    for r in rows:
        r["val"] = -1
    assert job.discover(c, 2026, {rv.digest(CIK)}) == a
    assert len({r[1] for r in a}) == len(a) == 98
    assert [r[-1] for r in a[:3]] == ["fixed", "adaptive", "learn"]


def test_once_daily_freeze_check_and_retry(tmp_path, monkeypatch):
    db = rv.Journal(tmp_path / "journal")
    c = client()
    cert = rv.digest("cert")

    def select(client, year, seen):
        return (
            []
            if rv.digest(CIK) in seen
            else [("frame", CIK, ACC, rv.assignment(rv.digest(CIK)))]
        )

    monkeypatch.setattr(job, "discover", select)

    def analyze(client, cik, accession):
        key = rv.digest(accession)
        with db.db() as q:
            assert q("SELECT filing FROM prospect_pick_v1").fetchone() == (key,)
        assert db.enroll(
            key,
            rv.digest(cik),
            "general",
            {"changed_order": False, "channel": job.CHANNEL},
        )
        db.finish(key, cert, "PASS", [], packet={"cik": cik}, instance=PACKET)
        return {
            "filing": {"accession": accession, "cik": cik, "acquisition": [1]},
            "certificate": {"certificate_hash": cert},
        }

    monkeypatch.setattr(job, "analyze", analyze)

    def fail(url):
        raise TimeoutError()

    monkeypatch.setattr(c, "get_bytes", fail)
    first = job.run(db, c, NOW, "rev")
    assert first["outcomes"] == {"ENROLLED": 1}
    assert first["checks"] == {"UNAVAILABLE": 1}
    assert job.run(db, c, NOW, "rev")["status"] == "ALREADY_CLAIMED"
    monkeypatch.setattr(c, "get_bytes", lambda url: instance((123, 0)))
    assert job.run(db, c, NOW + timedelta(days=1), "rev")["checks"] == {
        "CORROBORATED": 1
    }
    stats = db.report()
    assert stats["instance_checks"] == {"CORROBORATED": 1}
    assert (
        stats["arms"][rv.assignment(rv.digest(CIK))]["channels"][job.CHANNEL]["pass"]
        == 1
    )
    assert db.pending() == [cert] and stats["safety"] == "PENDING"
    assert job.run(db, c, NOW + timedelta(days=2), "rev")["checks"] == {}


@pytest.mark.parametrize("amount", [122, 123])
def test_machine_check_cannot_adjudicate_or_leak_to_training(
    tmp_path, monkeypatch, amount
):
    db = rv.Journal(tmp_path / "store")
    c = client()
    learn = next(str(i) for i in range(100) if rv.assignment(str(i)) == "learn")
    obs = [{"field": "cash", "ms": 100, "method": "concept", "success": 1, "gain": 1}]
    db.enroll("filing", learn, "general", {"changed_order": False})
    db.finish("filing", rv.digest("cert"), "PASS", obs, instance=PACKET)
    assert db.prior("other", "general") == (False, [])
    monkeypatch.setattr(c, "get_bytes", lambda url: instance((amount, 0)))
    monkeypatch.setattr(job, "discover", lambda *args: [])
    job.run(db, c, NOW, "rev")
    assert db.prior("other", "general") == (
        (True, []) if amount != 123 else (False, obs)
    )
    assert db.report()["safety"] == ("SUSPENDED" if amount != 123 else "PENDING")
    assert db.pending() == [rv.digest("cert")]


def test_floor_version_and_provenance():
    original = next(
        x
        for x in read("extension_inputs.json.gz")
        if x["annual"]["cik"] == "0001158895"
    )
    ctx = original["annual"]
    enabled = {**ctx, "liquidity_proof": LIQUIDITY_PROOF}
    assert filing_checks(original, ctx)[1]["status"] == "open"
    row = filing_checks(original, enabled)[1]
    assert (row["status"], row["basis"]) == ("clear", "lower")
    for key in row["bound_inputs"]:
        x = copy.deepcopy(original)
        for e in x["source_map"][key]:
            e["verified"] = False
        assert filing_checks(x, enabled)[1]["status"] != "clear"
    for key, value in [
        ("inventory", 0),
        ("current_assets", 1),
        ("cash", -1),
        ("current_liabilities", 0),
    ]:
        x = copy.deepcopy(original)
        x["current"][key] = value
        for e in x["source_map"].get(key, []):
            e["value"] = value
        assert filing_checks(x, enabled)[1]["status"] != "clear"
    x = copy.deepcopy(original)
    for e in x["source_map"]["cash"]:
        e["source_text"] = "us-gaap:RestrictedCash=10 USD"
    assert filing_checks(x, enabled)[1]["status"] == "open"
    assert (
        filing_checks(original, {**enabled, "conflicting_facts": ["cash"]})[1]["status"]
        == "open"
    )


@pytest.mark.parametrize("form", ["S-1", "10-K"])
def test_ineligible_frame_short_circuits_before_facts(monkeypatch, form):
    from finrisk.acquire import SelectionError, annual

    c = client()
    recent = {"accessionNumber": [ACC], "form": [form], "reportDate": [""]}
    monkeypatch.setattr(
        c, "submissions", lambda cik: {"cik": cik, "filings": {"recent": recent}}
    )
    monkeypatch.setattr(
        c, "companyfacts", lambda cik: pytest.fail("premature facts call")
    )
    with pytest.raises(SelectionError):
        annual(c, CIK, accession=ACC)
    assert c.calls == 0


def test_independent_release_binding_and_exhibit_selection(monkeypatch):
    from finrisk.release_check import check, read_statement

    c = client()
    other = "0000000001-26-000002"
    recent = {
        "accessionNumber": [ACC, other],
        "filingDate": ["2026-02-01", "2026-01-25"],
        "form": ["10-K", "8-K"],
        "items": ["", "2.02,9.01"],
    }
    monkeypatch.setattr(
        c, "submissions", lambda cik: {"cik": cik, "filings": {"recent": recent}}
    )
    names = [{"name": "exhibit991releasefy25.htm"}, {"name": "exhibit992.htm"}]
    monkeypatch.setattr(c, "get_json", lambda url: {"directory": {"item": names}})
    raw = b"""EX-99.1 2 Exhibit Consolidated Statements of Cash Flows (unaudited)
        Year ended December 31, 2025 2024 (in millions) Operating activities: Net income $ 6 5
        Net cash provided by operating activities 14.1 22.7 Investing activities:
        Capital expenditures (5.2) (8.7)"""
    monkeypatch.setattr(c, "get_bytes", lambda url: raw)
    facts = [
        {"item": "operating_cash_flow", "amount": 14100000},
        {"item": "capital_expenditure", "amount": 5200000},
    ]
    p = {**PACKET, "facts": facts}
    receipt = check(c, p)
    assert receipt["status"] == "MATCH" and receipt["accession"] == other
    assert receipt["url"].endswith("/000000000126000002/exhibit991releasefy25.htm")
    facts[-1]["amount"] += 1
    assert check(c, p)["status"] == "DIFFERENCE"
    for ambiguous in [
        raw + raw,
        raw.replace(b"2025", b"2024"),
        raw.replace(b"Year", b"Quarter"),
        raw.replace(b"millions", b"units"),
        raw.replace(b"EX-99.1", b"EX-99.2"),
    ]:
        assert read_statement(ambiguous, p["period"]) is None
    names.append({"name": "another-ex991.htm"})
    assert check(c, p)["status"] == "NO_UNIQUE_EXHIBIT"
    recent["filingDate"][1] = "2026-03-01"
    assert check(c, p)["status"] == "NO_UNIQUE_RELEASE"
