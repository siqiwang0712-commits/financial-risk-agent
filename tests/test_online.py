"""Public gateway boundary, comparative facts and downloadable records."""

import base64
import csv
import io
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError

import fitz
import pytest
from fastapi.testclient import TestClient
from finrisk import gateway
from finrisk.enterprise.decision import canonical_hash, material_decision_payload
from finrisk.enterprise.decision_bundle import DecisionBundle, verify_decision_bundle
from finrisk.online import DisclosureProvider
from finrisk.pipeline import FinRiskPipeline
from finrisk.workspace import Excerpts


@pytest.fixture
def browser(monkeypatch):
    monkeypatch.setattr(gateway.store, "principal", lambda key: 1)
    monkeypatch.setattr(gateway.store, "start", lambda *args: 200)
    monkeypatch.setattr(gateway.store, "update", lambda *args: 1)
    monkeypatch.setenv("FINRISK_SEC_USER_AGENT", "FinRisk qa@example.org")
    monkeypatch.setattr(gateway, "hits", gateway.OrderedDict())
    monkeypatch.setattr(gateway, "seen", gateway.OrderedDict())
    monkeypatch.setattr(
        gateway.PublicSEC,
        "submissions",
        lambda self, cik: {
            "cik": 1,
            "name": "Example",
            "sic": "3500",
            "filings": {
                "recent": {
                    "form": ["10-K", "10-K/A", "10-K"],
                    "reportDate": ["2026-01-31", "2026-01-31", "2025-01-31"],
                    "filingDate": ["2026-02-01", "2026-02-02", "2025-02-01"],
                    "accessionNumber": [
                        "0000000001-26-000001",
                        "0000000001-26-000002",
                        "0000000001-25-000001",
                    ],
                    "primaryDocument": ["report.htm", "amend.htm", "past.htm"],
                }
            },
        },
    )

    def facts(self, cik):
        return {
            "cik": 1,
            "facts": {
                "us-gaap": {
                    k: {
                        "units": {
                            "USD": [
                                {
                                    "val": n,
                                    "fy": 2025,
                                    "fp": "FY",
                                    "form": "10-K",
                                    "accn": "0000000001-26-000001",
                                    "filed": "2026-02-01",
                                    "end": "2026-01-31",
                                }
                            ]
                        }
                    }
                    for k, n in (
                        ("AssetsCurrent", 25),
                        ("LiabilitiesCurrent", 20),
                        ("LongTermDebt", 45),
                        ("CommercialPaper", 5),
                    )
                }
            },
        }

    monkeypatch.setattr(gateway.PublicSEC, "companyfacts", facts)
    monkeypatch.setattr(
        gateway.PublicSEC,
        "get_bytes",
        lambda *args: (
            b"""<html xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"><xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit><xbrli:context id="c"><xbrli:identifier>1</xbrli:identifier><xbrli:instant>2026-01-31</xbrli:instant></xbrli:context><ix:nonFraction name="us-gaap:AssetsCurrent" contextRef="c" unitRef="usd">25</ix:nonFraction><p>Liquidity and capital resources include operating cash and undrawn lines of credit. Commercial paper is due next year.</p></html>"""
        ),
    )
    with TestClient(gateway.app, base_url="https://testserver") as client:
        yield client


def submit(
    browser,
    service="openai",
    key="sk-" + "a" * 30,
    origin="https://testserver",
    token=None,
):
    return browser.post(
        "/api/online",
        headers={"origin": origin, "idempotency-key": token or str(uuid.uuid4())},
        json={"company": "1", "provider": service, "year": None, "key": key},
    )


def unpack(response):
    events = [json.loads(line) for line in response.text.splitlines()]
    assert events[0]["stage"] == "Retrieving financial statements"
    assert events[-2]["stage"] == "Preparing the report"
    files = {k: base64.b64decode(v) for k, v in events[-1]["files"].items()}
    record = json.loads(files["json"])
    assert json.loads(files["certificate"]) == record["certificate"]
    assert fitz.open(stream=files["pdf"], filetype="pdf").page_count >= 2
    assert len(list(csv.DictReader(io.StringIO(files["csv"].decode())))) == 22
    return record


def test_boundaries(browser, monkeypatch):
    assert browser.get("/api/online").json()["ready"]
    assert submit(browser, origin="https://foreign.example").status_code == 403
    monkeypatch.setenv("OPENAI_API_KEY", "never-used")
    assert submit(browser, key="").status_code == 400
    assert submit(browser, service="custom").status_code == 400
    monkeypatch.delenv("FINRISK_SEC_USER_AGENT")
    assert submit(browser).status_code == 503


def test_isolation(browser, monkeypatch):
    barrier = threading.Barrier(2)

    def run(self, payload):
        barrier.wait(timeout=8)
        deep = self.model == "deepseek-flash"
        assert self.api_key == "sk-" + ("b" if deep else "a") * 30
        assert self.endpoint.startswith(
            "https://api.deepseek.com/" if deep else "https://api.openai.com/"
        )
        assert payload["response_format"]["type"] == (
            "json_object" if deep else "json_schema"
        )
        return {
            "choices": [{"message": {"content": '{"claims":[]}'}}],
            "usage": {"prompt_tokens": 80, "completion_tokens": 6},
        }

    monkeypatch.setattr(DisclosureProvider, "_http_transport", run)
    with ThreadPoolExecutor(2) as pool:
        futures = [
            pool.submit(submit, browser, service, "sk-" + letter * 30)
            for service, letter in [("openai", "a"), ("deepseek", "b")]
        ]
        a, b = [unpack(x.result()) for x in futures]
    assert a["filing"]["model"] != b["filing"]["model"]
    for result in (a, b):
        assert result["filing"]["reported_tokens"] == 86
        assert result["inputs"]["current"]["total_debt"] == 50
        assert result["assessment"]["metrics"]["current_ratio"]["value"] == 1.25
        assert len(result["filing"]["amendments"]) == 1
        assert any(f["context"] == "c" for f in result["filing"]["facts"])
        assert "sk-" not in json.dumps(result)


@pytest.mark.parametrize(
    "code,status",
    [(401, "invalid credential"), (429, "quota or rate limit"), (0, "timeout")],
)
def test_partial(browser, monkeypatch, code, status):
    def fail(self, payload):
        if not code:
            raise TimeoutError
        raise HTTPError(self.endpoint, code, "sensitive detail", {}, None)

    monkeypatch.setattr(DisclosureProvider, "_http_transport", fail)
    token = str(uuid.uuid4())
    result = unpack(submit(browser, token=token))
    assert result["filing"]["narrative"] == status
    assert result["filing"]["requests"] == 1
    assert "sensitive detail" not in json.dumps(result)
    assert submit(browser, token=token).status_code == 409


@pytest.mark.parametrize(
    "name",
    [
        "apple",
        "home-depot",
        "amazon",
        "alphabet",
        "microsoft",
        "nvidia",
        "walmart",
        "ford",
        "exxon",
        "jpmorgan",
        "metlife",
        "american-airlines",
        "spirit",
    ],
)
def test_public_examples(name):
    folder = Path("frontend/public/examples")
    r = json.loads((folder / f"{name}.json").read_bytes())
    c = json.loads((folder / f"{name}.certificate.json").read_bytes())
    assert c == r["certificate"]
    assert verify_decision_bundle(
        DecisionBundle(**c["workflow"]),
        FinRiskPipeline(provider=Excerpts(None)).assurance.policy,
    )
    for key, field in (("inputs", "input_hash"), ("assessment", "output_hash")):
        assert canonical_hash(material_decision_payload(r[key])) == c["workflow"][field]
    from scripts.verify_online import verify

    assert verify(r, c)
    if name in ("apple", "home-depot"):
        assert r["management"]["coverage"] >= 18
        assert all(v["context"] for v in r["filing"]["facts"])
    risk = r["risk_assessment"]
    with fitz.open(folder / f"{name}.pdf") as pdf:
        page = pdf[0].get_text()
        assert r["assessment"]["company"] in page
        assert risk["rating"] in page
        if risk["score"] is not None:
            assert f"/ {risk['score']} /" in page
    for row in csv.DictReader((folder / f"{name}.csv").read_text().splitlines()):
        assert row["rating"] == risk["rating"]
        assert row["score"] == ("" if risk["score"] is None else str(risk["score"]))
        v = r["assessment"]["metrics"][row["metric"]]["value"]
        assert row["value"] == ("" if v is None else str(v))


def test_version_and_request_identity(browser):
    from finrisk import __version__

    payload = browser.get("/api/online").json()
    assert payload["runtime"] == gateway.app.version == __version__
    assert payload["version"] == "0.6"
    assert submit(browser, token="-" * 36).status_code == 400
    misplaced = "sk-" + "x" * 25
    result = browser.post(
        "/api/online",
        headers={"origin": "https://testserver", "idempotency-key": str(uuid.uuid4())},
        json={
            "company": misplaced,
            "provider": "openai",
            "year": None,
            "key": misplaced,
        },
    )
    assert result.status_code == 400 and misplaced not in result.text


def test_no_mixed_basis_efficiency_trend():
    from finrisk.metrics import calculate_metrics
    from finrisk.online import overview

    current = {"revenue": 365, "accounts_receivable": 30}
    previous = {"revenue": 365, "accounts_receivable": 10}
    metrics = calculate_metrics(current, 2026, previous)
    rows = overview(
        current,
        previous,
        {k: {"value": v.value} for k, v in metrics.items()},
        calculate_metrics(previous, 2025),
    )
    row = next(r for r in rows if r[0] == "Receivable days")
    assert row[1:] == ["20.00 days", "—", "—"]
