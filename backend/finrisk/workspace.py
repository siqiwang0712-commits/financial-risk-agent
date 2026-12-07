"""Tenant-scoped complete analysis using the existing agent and persistence boundary."""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .acquire import SelectionError, annual, cached
from .agent import FinancialRiskAgent
from .enterprise.auth import authorize
from .enterprise.decision import canonical_hash, material_decision_payload
from .enterprise.decision_bundle import verify_decision_bundle
from .enterprise.domain import Entity
from .exports import management
from .llm import StructuredLLMProvider, _NoCredentialRedirect, provider_from_env
from .process_isolation import run_spawned_worker
from .runtime import document_limits
from .xbrl import SecClient


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    company: str | None = Field(None, min_length=1, max_length=160)
    ticker: str | None = Field(None, pattern=r"^[a-zA-Z0-9.-]{1,20}$")
    cik: str | None = Field(None, pattern=r"^[0-9]{1,10}$")
    fiscal_year: int | None = Field(None, ge=1900, le=2100)
    accession: str | None = Field(None, pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")
    source: Literal["sec", "cache"] = "sec"
    mode: Literal["complete"] = "complete"

    @model_validator(mode="after")
    def identity(self):
        if sum(bool(x) for x in (self.company, self.ticker, self.cik)) != 1:
            raise ValueError("Supply one company, ticker or CIK.")
        return self


def permission(actor, action):
    try:
        authorize(actor, action, actor.organization_id)
    except PermissionError as exc:
        raise HTTPException(403, "Your role does not permit this action.") from exc


def entity_for(service, actor, name, identity):
    permission(actor, "write")
    org = actor.organization_id
    key = "ent_" + canonical_hash([org, identity])[:32]
    try:
        return service.repository.get_entity(org, key)
    except KeyError:
        pass
    # An unverified PDF name must never attach itself to an SEC issuer.
    item = Entity(key, org, name)
    event = service._event(
        org, actor.user_id, "entity.created", "entity", key, {"name": name}
    )
    return service.repository.save(item, event)


class Excerpts:
    """No document names, unrelated pages or raw provider exceptions leave this boundary."""

    def __init__(self, provider):
        self.provider = provider
        self.model_id = getattr(provider, "model_id", "disabled")
        self.prompt_version = getattr(provider, "prompt_version", "disabled")
        self.status = "disabled" if not provider else "no relevant text"

    @property
    def call_logs(self):
        return self.provider.call_logs if self.provider else []

    def extract(self, pages, document, year):
        if not self.provider:
            raise RuntimeError("External narrative review disabled")
        selection = {}
        for n, page in sorted(pages.items()):
            match = re.search(
                r"going concern|material (?:uncertaint|weakness)|risk factors|management.s discussion|auditor|accounting (?:change|polic)|liquidity|covenant|default",
                page,
                re.IGNORECASE,
            )
            if match:
                selection[n] = page[max(0, match.start() - 160) : match.end() + 620]
                if len(selection) == 8:
                    break
        if not selection:
            raise RuntimeError("No relevant excerpts")
        try:
            result = self.provider.extract(selection, "Filing excerpts", year)
        except Exception as exc:  # noqa: BLE001 - suppress arbitrary provider exceptions
            cause = exc.__cause__ or exc
            self.status = {
                401: "invalid credential",
                403: "access denied",
                429: "quota or rate limit",
                404: "model unavailable",
            }.get(
                getattr(cause, "code", None),
                "timeout"
                if isinstance(cause, TimeoutError)
                else "provider unavailable",
            )
            raise RuntimeError(self.status) from None
        self.status = "excerpts reviewed"
        return [
            replace(c, evidence=replace(c.evidence, document=document)) for c in result
        ]


def analyze_worker(queue, root, params, pdf):
    try:
        source = params["source"]
        provider = (
            provider_from_env()
            if source == "sec" or (pdf and os.getenv("FINRISK_PDF_EXCERPTS") == "1")
            else None
        )
        if isinstance(provider, StructuredLLMProvider):
            provider.http_timeout = min(12.0, document_limits().timeout_seconds / 4)
        adapter = Excerpts(
            provider if isinstance(provider, StructuredLLMProvider) else None
        )
        agent = FinancialRiskAgent(Path(root), adapter)
        if pdf:
            path = Path(pdf)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            name = params["company"]
            state = agent.run_document(
                name, params["fiscal_year"], path, "PDF " + digest
            )
            meta = {
                "source": "PDF",
                "sha256": digest,
                "identity": "User-confirmed company and year",
                "extraction": (state.assessment or {}).get("extraction"),
            }
        else:
            query = params.get("company") or params.get("ticker") or params["cik"]
            year = params.get("fiscal_year")
            accession = params.get("accession")
            if source == "cache":
                data = cached(query, year)
                if accession and data[5]["accession"] != accession:
                    raise SelectionError(
                        "Requested accession does not match the cache."
                    )
            else:
                contact = os.getenv("FINRISK_SEC_USER_AGENT", "")
                if "@" not in contact:
                    raise SelectionError(
                        "SEC contact is not configured. Select cached data or upload a PDF."
                    )
                data = annual(
                    SecClient(
                        contact,
                        pause_seconds=0.25,
                        max_retries=1,
                        open_url=urllib.request.build_opener(
                            _NoCredentialRedirect()
                        ).open,
                    ),
                    query,
                    year,
                    accession,
                )
            name, fy, current, previous, refs, meta, pages = data
            state = agent.run(
                name, fy, current, previous, pages, meta["url"], entity_type=meta.get("entity_type", "industrial"), source_map=refs
            )
        if state.status == "FAILED":
            raise SelectionError(
                "Analysis failed. Check the statement and reporting period."
            )
        meta["narrative"] = adapter.status
        meta["requests"] = len(adapter.call_logs)
        meta["reported_tokens"] = (
            sum(log.input_tokens + log.output_tokens for log in adapter.call_logs)
            or None
        )
        meta["warnings"] = [
            w for w in state.warnings if w.startswith("narrative extraction returned")
        ]
        inputs = state.analysis_snapshot["frozen_input"]
        if isinstance(inputs.get("pages"), dict):
            inputs["pages"] = {str(k): v for k, v in inputs["pages"].items()}
        state.analysis_snapshot["frozen_output"]["filing"] = meta
        queue.put(("ok", state))
    except SelectionError as exc:
        queue.put(("selection", str(exc)))
    except Exception:  # noqa: BLE001 - sanitize at the worker boundary
        queue.put(("pdf" if pdf else "source", None))


def records(service, actor):
    permission(actor, "read")
    return [
        e.payload
        for e in reversed(service.repository.list_events(actor.organization_id))
        if e.action == "analysis.executed" and "workspace" in e.payload
    ]


def read_record(service, actor, snapshot_id):
    entry = next(
        (e for e in records(service, actor) if e["snapshot_id"] == snapshot_id), None
    )
    if not entry:
        raise HTTPException(404, "Analysis unavailable.")
    try:
        repo = service.repository
        org = actor.organization_id
        s = repo.get_snapshot(org, snapshot_id)
        b = repo.get_decision_bundle(org, s.entity_id, entry["decision_bundle_id"])
        out = s.frozen_output
        if not (
            b.organization_id == s.organization_id == org
            and b.entity_id == s.entity_id == entry["entity_id"]
            and b.bundle_id == entry["decision_bundle_id"]
            and b.certificate_hash
            and verify_decision_bundle(b, service.assurance_policy)
            and b.input_hash
            == s.input_hash
            == canonical_hash(material_decision_payload(s.frozen_input))
            and b.output_hash
            == s.output_hash
            == canonical_hash(material_decision_payload(out))
            and b.final_decision == out["final_decision"]
            and b.assurance == out["assurance"]
        ):
            raise ValueError
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(409, "Record failed integrity checks.") from exc
    return {
        "management": management(out),
        "id": s.id,
        "entity_id": s.entity_id,
        "created_at": s.created_at,
        "inputs": {k: v for k, v in s.frozen_input.items() if k != "pages"},
        "assessment": out,
        "certificate": b.to_dict(),
    }


# Spawned workers are bounded per API process. PostgreSQL rate limits apply across replicas.
_active = set()


async def complete(request: Request, service, actor, persist, root, params, pdf=None):
    permission(actor, "write")
    org = actor.organization_id
    token = request.headers.get("Idempotency-Key")
    if token and not re.fullmatch(r"[A-Za-z0-9_-]{12,100}", token):
        raise HTTPException(400, "Invalid idempotency key.")
    key = canonical_hash([actor.user_id, token]) if token else None
    fingerprint = canonical_hash(
        [params, hashlib.sha256(pdf.read_bytes()).hexdigest() if pdf else None]
    )
    if key:
        for item in records(service, actor):
            if item.get("request_key") == key:
                if item["fingerprint"] != fingerprint:
                    raise HTTPException(
                        409, "Request key already used for different input."
                    )
                return read_record(service, actor, item["snapshot_id"])
    if org in _active or len(_active) >= int(
        os.getenv("FINRISK_WORKSPACE_CONCURRENCY", "4")
    ):
        raise HTTPException(429, "Analysis already running. Try again shortly.")
    _active.add(org)
    try:
        task = asyncio.create_task(
            run_spawned_worker(
                analyze_worker,
                (str(root), params, str(pdf) if pdf else None),
                timeout=document_limits().timeout_seconds,
            )
        )
        try:
            while not task.done():
                await asyncio.wait([task], timeout=0.2)
                if await request.is_disconnected():
                    raise HTTPException(499, "Request cancelled.")
            status, state = task.result()
        except TimeoutError as exc:
            raise HTTPException(
                504, "Analysis timed out. Try a smaller filing."
            ) from exc
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        if status == "selection":
            raise HTTPException(422, state)
        if status == "pdf":
            raise HTTPException(
                422, "No reliable figures. Check the year or provide a searchable PDF."
            )
        if status != "ok":
            raise HTTPException(
                503, "SEC data unavailable. Retry, select the cache or upload a PDF."
            )
        out = state.analysis_snapshot["frozen_output"]
        meta = out["filing"]
        identity = (
            ("SEC", meta["cik"]) if not pdf else ("PDF", out["company"].casefold())
        )
        entity = entity_for(service, actor, out["company"], identity)
        summary = {
            "company": out["company"],
            "year": out["reporting_period"],
            "source": meta["source"],
        }
        persist(
            state,
            actor,
            entity.id,
            {"workspace": summary, "request_key": key, "fingerprint": fingerprint},
        )
        return read_record(service, actor, state.analysis_snapshot["id"])
    finally:
        _active.discard(org)
