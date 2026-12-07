"""Small synchronous client for an existing private FinRisk service."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit


class _Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class FinRiskClient:
    def __init__(self, *, api_key: str, base_url: str, timeout: float = 120):
        u = urlsplit(base_url)
        if (
            not api_key
            or u.username is not None
            or not u.hostname
            or u.query
            or u.fragment
            or u.path not in ("", "/")
            or not (
                u.scheme == "https"
                or (
                    u.scheme == "http"
                    and u.hostname in {"localhost", "127.0.0.1", "::1"}
                )
            )
        ):
            raise ValueError(
                "Use an HTTPS service origin or HTTP loopback and a FinRisk credential."
            )
        self._url = base_url.rstrip("/") + "/api/v1/analyses"
        self._headers = {"X-API-Key": api_key}
        self.timeout = timeout
        self._open = urllib.request.build_opener(_Direct()).open

    def _request(self, path="", data=None, key=None):
        headers = self._headers.copy()
        if key:
            headers.update({"Idempotency-Key": key, "Content-Type": "application/json"})
        req = urllib.request.Request(self._url + path, data=data, headers=headers)
        try:
            with self._open(req, timeout=self.timeout) as res:
                return res.read()
        except urllib.error.HTTPError as e:
            message = {
                401: "Check your FinRisk credential",
                403: "Permission denied",
                409: "Conflicting request or record",
                422: "Check company, source and year",
                429: "Request limit reached",
                503: "Source unavailable",
            }.get(e.code, "Request failed")
            raise RuntimeError(f"{message} (HTTP {e.code})") from None
        except (OSError, TimeoutError):
            raise RuntimeError("FinRisk connection failed or timed out.") from None

    def analyze(
        self,
        *,
        company: str | None = None,
        ticker: str | None = None,
        cik: str | None = None,
        source: str = "sec",
        mode: str = "complete",
        fiscal_year: int | None = None,
        accession: str | None = None,
        idempotency_key: str | None = None,
    ) -> AnalysisResult:
        fields = {
            "company": company,
            "ticker": ticker,
            "cik": cik,
            "source": source,
            "mode": mode,
            "fiscal_year": fiscal_year,
            "accession": accession,
        }
        data = json.dumps({k: v for k, v in fields.items() if v is not None}).encode()
        return AnalysisResult(
            self,
            json.loads(
                self._request(data=data, key=idempotency_key or uuid.uuid4().hex)
            ),
        )


class AnalysisResult:
    def __init__(self, client: FinRiskClient, record: dict):
        self.record = record
        self._client = client
        self.id = record["id"]
        if not re.fullmatch("snapshot_[a-f0-9]{32}", self.id):
            raise ValueError("Invalid analysis identity")

    def export_report(self, path: str | Path, kind: str = "pdf") -> Path:
        if kind not in {"pdf", "csv", "json", "certificate"}:
            raise ValueError("Unsupported report format")
        result = self._client._request(f"/{self.id}/{kind}")
        target = Path(path)
        target.write_bytes(result)
        return target
