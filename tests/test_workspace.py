import json
from pathlib import Path
from urllib.error import HTTPError

import pymupdf
import pytest
from fastapi.testclient import TestClient
from finrisk import FinRiskClient, api
from finrisk.acquire import CACHE, SelectionError, cached, resolve
from finrisk.enterprise.domain import Role
from finrisk.enterprise.security import issue_api_key
from finrisk.exports import cell
from finrisk.workspace import Excerpts
from finrisk.xbrl import SecClient

URL = "/api/v1/analyses"
CASES = "/api/v1/enterprise/risk-cases"


def member(role=Role.ANALYST, org=None):
    if not org:
        org = api.enterprise_service.create_organization("Test", "owner").id
    token, cred = issue_api_key(org, "staff", role)
    api.credential_store.register(cred)
    return TestClient(api.app, headers={"X-API-Key": token}), org


def test_reports_and_roles():
    c, org = member()
    headers = {"Idempotency-Key": "example-request-1"}
    data = {"company": "Apple", "source": "cache"}
    r = c.post(URL, json=data, headers=headers)
    assert r.status_code == 200, r.text[:180]
    record = r.json()
    assert record["assessment"]["final_decision"] == "ABSTAIN"
    saved = URL + "/" + record["id"]
    assert c.post(URL, json=data, headers=headers).json()["id"] == record["id"]
    assert (
        c.post(URL, json={**data, "company": "F"}, headers=headers).status_code == 409
    )
    other, _ = member()
    viewer, _ = member(Role.VIEWER, org)
    assert viewer.post(URL, json=data).status_code == 403
    assert other.get(saved).status_code == 404
    for kind in ("pdf", "json", "csv", "certificate"):
        path = saved + "/" + kind
        assert other.get(path).status_code == 404
        export = viewer.get(path)
        assert export.status_code == 200
        assert "no-store" in export.headers["cache-control"]
        assert b"frk_" not in export.content
        if kind == "pdf":
            with pymupdf.open(stream=export.content, filetype="pdf") as doc:
                assert "ABSTAIN" in doc[0].get_text()
        if kind == "certificate":
            assert export.json() == record["certificate"]
        if kind == "csv":
            assert "current_ratio" in export.text
        if kind == "json":
            assert export.json() == record
    case = c.post(
        CASES,
        json={
            "snapshot_id": record["id"],
            "entity_id": record["entity_id"],
            "domain": "liquidity",
            "rationale": "Check cash",
        },
    )
    assert case.status_code == 200
    note = CASES + "/" + case.json()["id"] + "/comments"
    reviewer, _ = member(Role.REVIEWER, org)
    assert c.post(note, json={"text": "attempt"}).status_code == 422
    assert (
        reviewer.post(note, json={"text": "Follow up"}).json()["comments"][0]["text"]
        == "Follow up"
    )
    assert reviewer.get(saved).json()["certificate"] == record["certificate"]


def test_private_document():
    c, _ = member()
    with pymupdf.open() as doc:
        doc.new_page().insert_text(
            (72, 72),
            "BALANCE SHEET 2023\nCurrent assets 1,250\nCurrent liabilities 500\nTotal assets 5,000",
        )
        pdf = doc.tobytes()
    files = {"file": ("confidential.pdf", pdf, "application/pdf")}
    r = c.post(
        "/api/v1/documents/analyze",
        data={"company": "Test", "fiscal_year": 2023, "workspace": "true"},
        files=files,
    )
    assert r.status_code == 200, r.text[:150]
    assert r.json()["assessment"]["filing"]["narrative"] == "disabled"
    assert "confidential.pdf" not in r.text
    assert "pages" not in r.json()["inputs"]
    assert r.json()["inputs"]["current"]


@pytest.mark.parametrize("status", [401, 403, 404, 429, 500])
def test_provider_boundary(status):
    class Provider:
        def extract(self, pages, title, year):
            assert len(pages) == 8 and max(map(len, pages.values())) < 830
            assert "private" not in str(pages)
            raise HTTPError("url", status, "secret", {}, None)

    limited = Excerpts(Provider())
    with pytest.raises(RuntimeError) as e:
        limited.extract(
            {i: "Risk factors" + "x" * 5000 + "private" for i in range(16)},
            "name",
            2023,
        )
    assert "secret" not in str(e.value)
    assert limited.status != "excerpts reviewed"


def test_selection_and_security():
    rows = json.loads(Path("frontend/lib/research.json").read_text())["filings"]
    assert len(CACHE) == 90
    assert all(
        all(r[k] == v for k, v in x.items()) for x, r in zip(CACHE, rows, strict=True)
    )
    assert cached("320193")[0] == "AAPL"
    with pytest.raises(SelectionError):
        cached("fake")
    with pytest.raises(SelectionError):
        resolve(type("Fake", (), {"get_json": lambda *_: {}})(), "unknown")
    for text in [" =2+2", "\t@x", "-cmd", "+x"]:
        assert cell(text).startswith("'")
    assert cell(-3) == -3
    for url in (
        "http://example.org",
        "https://admin@example.org",
        "https://example.org/#frag",
    ):
        with pytest.raises(ValueError):
            FinRiskClient(base_url=url, api_key="test")
    assert resolve(SecClient, "123") == "0000000123"


def test_annual_bound_to_accession_and_period():
    from finrisk.acquire import annual

    class Source(SecClient):
        def get_json(self, url, cache_key=None):
            return {"1": {"title": "Company", "cik_str": 1, "ticker": "FOO"}}

        def submissions(self, cik):
            return {
                "cik": 1,
                "name": "Company",
                "filings": {
                    "recent": {
                        "form": ["10-K", "10-Q"],
                        "reportDate": ["2023-12-31", "2024-03-31"],
                        "filingDate": ["2024-02-01", "2024-04-01"],
                        "accessionNumber": [
                            "0000000001-24-000001",
                            "0000000001-24-000002",
                        ],
                        "primaryDocument": ["report.htm", "q.htm"],
                    }
                },
            }

        def companyfacts(self, cik):
            row = {
                "accn": "0000000001-24-000001",
                "val": 400,
                "fy": 2023,
                "fp": "FY",
                "end": "2023-12-31",
                "filed": "2024-02-01",
                "form": "10-K",
            }
            return {
                "cik": 1,
                "facts": {
                    "us-gaap": {
                        "AssetsCurrent": {
                            "units": {
                                "USD": [
                                    row,
                                    {**row, "val": 500, "end": "2022-12-31"},
                                    {**row, "val": 600, "accn": "0000000001-24-000002"},
                                ],
                                "EUR": [{**row, "val": 100}],
                            }
                        }
                    }
                },
            }

        def get_bytes(self, url, cache_key=None):
            return b"<ix:header>ignore</ix:header><p>Risk factors</p>"

    client = Source("test contact@example.org")
    data = annual(client, "FOO", 2023, "0000000001-24-000001")
    assert data[2] == {"current_assets": 400}
    assert data[-1] == {1: "Risk factors"}
    with pytest.raises(SelectionError):
        annual(client, "FOO", 2022, "0000000001-24-000001")
    with pytest.raises(SelectionError):
        annual(client, "FOO", 2024)
    with pytest.raises(SelectionError):
        annual(client, "FOO", 2023, "0000000001-24-000009")


def test_sdk_round_trip(tmp_path):
    from io import BytesIO

    from finrisk.client import _Direct

    c = FinRiskClient(base_url="http://127.0.0.1:8000", api_key="access")
    assert _Direct().redirect_request(None, None, None, None, None, None) is None

    def transport(req, timeout):
        assert req.get_header("X-api-key") == "access" and timeout == 120
        if req.data:
            assert json.loads(req.data) == {
                "ticker": "AAPL",
                "source": "cache",
                "mode": "complete",
            }
            assert req.get_header("Idempotency-key")
            return BytesIO(json.dumps({"id": "snapshot_" + "0" * 32}).encode())
        assert req.full_url.endswith("/pdf")
        return BytesIO(b"fixture")

    c._open = transport
    result = c.analyze(ticker="AAPL", source="cache")
    assert result.export_report(tmp_path / "test.pdf").read_bytes() == b"fixture"
    with pytest.raises(ValueError):
        result.export_report("bad", "unknown")

    def reject(req, timeout):
        raise HTTPError(req.full_url, 403, "private", {}, None)

    c._open = reject
    with pytest.raises(RuntimeError, match="Permission denied"):
        c.analyze(ticker="AAPL")

    def timeout_error(*a, **kw):
        raise TimeoutError

    c._open = timeout_error
    with pytest.raises(RuntimeError, match="timed out"):
        c.analyze(ticker="AAPL")


def test_unavailable_sec_and_ambiguous_input(monkeypatch):
    monkeypatch.delenv("FINRISK_SEC_USER_AGENT", raising=False)
    c, _ = member()
    assert c.post(URL, json={"company": "Apple", "ticker": "AAPL"}).status_code == 422
    assert c.post(URL, json={"ticker": "AAPL", "api_key": "secret"}).status_code == 422
    assert c.post(URL, json={"ticker": "AAPL"}).status_code == 422
    assert (
        c.post(
            URL, json={"ticker": "AAPL"}, headers={"Idempotency-Key": "short"}
        ).status_code
        == 400
    )
    assert c.get(URL + "/invalid").status_code == 404


def test_provider_timeout_and_source_binding():
    from finrisk.domain import Evidence, NarrativeClaim

    class Transport:
        def extract(self, pages, title, year):
            if year == 2022:
                raise TimeoutError
            assert title == "Filing excerpts"
            return [
                NarrativeClaim(
                    "Liquidity", "liquidity", Evidence(title, 1, "Liquidity", year)
                )
            ]

    adapter = Excerpts(Transport())
    assert (
        adapter.extract({1: "Liquidity"}, "Report", 2023)[0].evidence.document
        == "Report"
    )
    with pytest.raises(RuntimeError, match="timeout"):
        adapter.extract({1: "Liquidity"}, "Report", 2022)
    with pytest.raises(RuntimeError):
        Excerpts(None).extract({}, "File", 2023)
    with pytest.raises(RuntimeError):
        adapter.extract({1: "unrelated"}, "File", 2023)


def test_private_preflight_collects_setup_problems_without_creating_home(
    tmp_path, monkeypatch
):
    from scripts import workspace

    root = tmp_path / "checkout"
    home = root / "private"
    monkeypatch.setattr(workspace, "ROOT", root)
    monkeypatch.setattr(workspace.shutil, "which", lambda _: None)
    monkeypatch.setenv("DATABASE_URL", "do-not-print-this")
    issues = " ".join(workspace.preflight(home))
    assert "Node.js" in issues and "npm ci" in issues and "FINRISK_HOME" in issues
    assert "do-not-print-this" not in issues and not home.exists()


def test_pdf_preview_is_local_and_marks_reconstructed_rows(
    tmp_path, monkeypatch, capsys
):
    import sys

    from scripts import workspace

    pdf = tmp_path / "cells.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        for i, row in enumerate(
            [("BALANCE SHEET", "2025", "2024"), ("Total current assets", "200", "180")]
        ):
            for x, text in zip((40, 280, 340), row):
                page.insert_text((x, 80 + 28 * i), text)
        doc.save(pdf)
    home = tmp_path / "empty"
    monkeypatch.setenv("FINRISK_HOME", str(home))
    monkeypatch.setattr(
        sys, "argv", ["workspace", "--preview-pdf", str(pdf), "--year", "2025"]
    )
    workspace.main()
    out = capsys.readouterr().out
    assert "2025  current_assets  200" in out and "2024  current_assets  180" in out
    assert "p.1" in out and "Manual review required" in out
    assert not home.exists()
    pdf.write_bytes(b"wrong type")
    with pytest.raises(ValueError, match="Expected a PDF"):
        workspace.preview_pdf(pdf, 2025)


def test_workspace_reserves_its_own_loopback_endpoint_when_port_is_taken():
    import socket

    from scripts.workspace import bind_api

    with socket.socket() as other, socket.socket() as owned:
        other.bind(("127.0.0.1", 0))
        port = other.getsockname()[1]
        address = bind_api(owned, port)
        assert owned.getsockname()[1] != port
        assert address == f"http://127.0.0.1:{owned.getsockname()[1]}"
