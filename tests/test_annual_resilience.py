"""Authorization, offline replay and optional model failure regressions."""

import csv
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from finrisk import annual_decision, annual_sensitivity
from finrisk.agent import FinancialRiskAgent
from finrisk.assurance.engine import verify_assurance_payload
from finrisk.domain import Evidence, NarrativeClaim
from finrisk.enterprise.decision import canonical_hash
from finrisk.enterprise.domain import AnalysisSnapshot
from finrisk.exports import export_response
from finrisk.workspace import Excerpts

from scripts.verify_online import verify

SAMPLES = Path("frontend/public/examples")


def sample(name):
    return json.loads((SAMPLES / f"{name}.json").read_bytes())


def analyze(name, provider=None, pages=None):
    x = sample(name)["inputs"]
    x["source_map"] = {
        k: [Evidence(**e) for e in refs] for k, refs in x["source_map"].items()
    }
    x["pages"] = pages or {}
    context = x.pop("annual")
    return FinancialRiskAgent(provider=provider or Excerpts(None)).run(
        **x, annual_context=context
    )


@pytest.mark.parametrize(
    "slug,n,decisions",
    [
        ("apple", 11, {"REVIEW": 9, "ABSTAIN": 2}),
        ("microsoft", 12, {"REVIEW": 10, "ABSTAIN": 2}),
        ("jpmorgan", 13, {"REVIEW": 13}),
        ("home-depot", 9, {"REVIEW": 9}),
    ],
)
def test_authorized_trials_and_exports(slug, n, decisions):
    state = analyze(slug)
    record = sample(slug)
    report = state.assessment["final_sensitivity"]
    assert report == record["assessment"]["final_sensitivity"]
    assert verify(record, record["certificate"])
    assert report["completed"] == report["eligible"] == n
    assert report["not_evaluated"] == 0
    assert Counter(r["final_decision"] for r in report["trials"]) == decisions
    assert report["changes"] == n - decisions.get(state.decision, 0)
    fast = state.assurance["evidence_fragility"]["ablations"]
    assert all(
        r["scope"] == "PROPOSAL_ONLY" and r["final_decision_impact"] is None
        for r in fast
    )
    assert {r["evidence_id"] for r in fast} == {
        r["evidence_id"] for r in report["trials"]
    }
    if slug == "apple":
        assert all(not r["proposed_decision_change"] for r in fast)
        assert any(
            {"commercial_paper", "short_term_debt", "total_debt"} == set(r["inputs"])
            for r in report["trials"]
        )
        inventory = next(r for r in report["trials"] if "inventory" in r["inputs"])
        assert inventory["proposed_decision"] == "PASS" and not inventory["admitted"]
        assert "distribution_unknown" in inventory["blockers"]
    row = next(csv.DictReader((SAMPLES / f"{slug}.csv").read_text().splitlines()))
    assert int(row["final_decision_changes"]) == report["changes"]


def test_legacy_proposal_semantics_and_no_mixed_schema():
    payload = sample("apple")["assessment"]["assurance"]

    def valid():
        payload["certificate_hash"] = canonical_hash(
            {k: v for k, v in payload.items() if k != "certificate_hash"}
        )
        return verify_assurance_payload(payload)

    rows = payload["evidence_fragility"]["ablations"]
    rows[0]["final_decision_impact"] = False
    assert not valid()
    for r in rows:
        del r["scope"]
        r["final_decision_impact"] = r["proposed_decision_change"]
    assert valid()
    rows[-1]["scope"] = "PROPOSAL_ONLY"
    assert not valid()


def test_bounded_and_incomplete_trials(monkeypatch):
    monkeypatch.setattr(annual_sensitivity, "MAX_TRIALS", 1)
    state = analyze("apple")
    assert state.assessment["final_sensitivity"]["not_evaluated"] == 10
    refs = {
        "inventory": [
            Evidence(**e) for e in sample("apple")["inputs"]["source_map"]["inventory"]
        ]
    }
    failed = annual_sensitivity.evaluate(
        state, refs, lambda _: SimpleNamespace(status="FAILED")
    )
    assert failed["changes"] is None and failed["not_evaluated"] == 1
    assert failed["trials"][0]["final_decision_impact"] is None


class Provider:
    model_id = "fixture"
    prompt_version = "v1"
    call_logs = (SimpleNamespace(estimated_cost_usd=0.123),)
    calls = 0

    def __init__(self, mode):
        self.mode = mode

    def extract(self, pages, document, year):
        self.calls += 1
        if self.mode == "failed":
            raise TimeoutError("private provider message")
        if self.mode == "empty":
            return []
        return [
            NarrativeClaim(
                pages[10], "liquidity", Evidence(document, 10, pages[10], year)
            ),
            NarrativeClaim(
                "ungrounded", "liquidity", Evidence(document, 9, "invented", year)
            ),
        ]


@pytest.mark.parametrize("mode", ["failed", "empty", "mixed"])
def test_offline_replay_no_second_extraction_even_during_trials(mode):
    provider = Provider(mode)
    state = analyze(
        "apple", provider, {9: "Refinancing risk", 10: "Liquidity remains strong."}
    )
    assert state.decision_bundle, state.warnings
    snapshot = AnalysisSnapshot(**json.loads(json.dumps(state.analysis_snapshot)))
    packet = snapshot.frozen_input["disclosure"]
    assert packet["failed"] == (mode != "mixed")
    if mode == "mixed":
        assert len(packet["accepted"]) == packet["rejected"] == 1
    assert "invented" not in json.dumps(
        packet
    ) and "private provider message" not in json.dumps(packet)
    assert provider.calls == 1
    agent = FinancialRiskAgent(provider=provider)
    assert agent.replay(snapshot)["diff"]["match"]
    assert FinancialRiskAgent(provider=Excerpts(None)).replay(snapshot)["diff"]["match"]
    changed = deepcopy(snapshot)
    changed.frozen_input["current"]["total_assets"] = 0
    assert agent.replay(changed)["reason"] == "SNAPSHOT_MISMATCH"
    changed = deepcopy(snapshot)
    changed.component_versions["rules"] = "changed"
    assert agent.replay(changed)["status"] == "VERSION_MISMATCH"
    snapshot.frozen_input.pop("disclosure")
    assert agent.replay(snapshot)["reason"] == "MISSING_FROZEN_DISCLOSURE"
    assert provider.calls == 1


@pytest.mark.parametrize(
    "name,component", [("apple", "outlook"), ("jpmorgan", "regulatory")]
)
def test_optional_model_loss_preserves_authority_and_replays_after_recovery(
    monkeypatch, name, component
):
    record = sample(name)
    original = record["assessment"]

    def unavailable(*args):
        raise ValueError("private detail")

    with monkeypatch.context() as ctx:
        ctx.setattr(annual_decision, component, unavailable)
        state = analyze(name)
        assert state.decision_bundle
        a = state.assessment
        assert a["context_status"][component] == "UNAVAILABLE"
        assert a["annual_screen"][component] is None
        for k in (
            "overall_score",
            "proposed_decision",
            "final_decision",
            "assurance",
            "final_sensitivity",
        ):
            assert json.loads(json.dumps(a[k])) == original[k]
        record.update(
            assessment=a,
            inputs=state.analysis_snapshot["frozen_input"],
            certificate=state.decision_bundle,
            id=state.decision_bundle["bundle_id"],
        )
        for kind in ("csv", "pdf", "json", "certificate"):
            body = export_response(record, kind).body
            assert body and b"private detail" not in body
        download = json.loads(export_response(record, "json").body)
        assert verify(download, download["certificate"])
    assert verify(download, download["certificate"])


def test_peer_reference_is_mandatory(monkeypatch):
    def broken(*args):
        raise ValueError("Invalid reference")

    monkeypatch.setattr(annual_decision, "peers", broken)
    assert not analyze("apple").decision_bundle


def test_persisted_projection_and_frozen_reference():
    from finrisk.assurance.shift import ReferenceProfile
    from finrisk.enterprise.decision import create_snapshot

    reference = ReferenceProfile("local", "1", feature_bounds={"current_ratio": (0, 3)})
    provider = Provider("mixed")
    agent = FinancialRiskAgent(provider=provider)
    state = agent.run(
        "Company",
        2025,
        {"current_assets": 12, "current_liabilities": 10},
        pages={9: "Test.", 10: "Liquidity remains strong."},
        assurance_reference=reference,
    )
    original = state.analysis_snapshot
    stored = create_snapshot(
        "org",
        "entity",
        json.loads(json.dumps(original["frozen_input"])),
        {
            **original["frozen_output"],
            "agent": state.decision_summary(),
            "filing": {"source": "PDF"},
        },
        original["document_versions"],
        original["component_versions"],
    )
    result = agent.replay(stored)
    assert result["diff"]["match"]
    assert result["preserved_metadata"] == ["filing"]
    assert provider.calls == 1


@pytest.mark.parametrize("bad", [{}, {"percentile": float("nan")}])
def test_malformed_context_is_hidden(monkeypatch, bad):
    monkeypatch.setattr(annual_decision, "outlook", lambda *args: bad)
    state = analyze("apple")
    assert state.decision == "PASS"
    assert state.assessment["context_status"]["outlook"] == "UNAVAILABLE"
    assert state.assessment["annual_screen"]["outlook"] is None
