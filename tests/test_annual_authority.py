"""Matched adverse-only replays and negative controls for the annual policy."""

import csv
import json
from datetime import date
from pathlib import Path

import pytest
from finrisk.agent import FinancialRiskAgent
from finrisk.annual_decision import filing_context
from finrisk.banking import bank_checks, bank_metrics
from finrisk.domain import Evidence
from finrisk.industry import ARTIFACT, peers
from finrisk.online import Review
from finrisk.screening import filing_checks

from scripts.annual_calibration import evaluate, fit, readiness, split
from scripts.build_industry_peers import build
from scripts.verify_online import verify

SAMPLES = Path("frontend/public/examples")


def sample(slug="apple"):
    return json.loads((SAMPLES / f"{slug}.json").read_bytes())


def run(r, annual=True):
    inputs = dict(r["inputs"])
    ctx = inputs.pop("annual")
    inputs["source_map"] = {
        k: [Evidence(**v) for v in vs] for k, vs in inputs["source_map"].items()
    }
    agent = FinancialRiskAgent(provider=Review(None, lambda _: None))
    state = agent.run(**inputs, annual_context=ctx if annual else None)
    assert state.decision_bundle, state.warnings
    assert not state.assurance["automation_allowed"]
    return state.assessment


@pytest.mark.parametrize(
    "slug,expected,score",
    [
        ("apple", "PASS", 19),
        ("microsoft", "PASS", 37),
        ("home-depot", "REVIEW", 53),
        ("jpmorgan", "REVIEW", 19),
    ],
)
def test_paired_replay_retains_alerts_and_score(slug, expected, score):
    r = sample(slug)
    assert verify(r, json.loads((SAMPLES / f"{slug}.certificate.json").read_bytes()))
    old, new = run(r, False), run(r)
    assert old["final_decision"] == "REVIEW"
    assert old["triggered_rules"] == new["triggered_rules"]
    assert old["overall_score"] == new["overall_score"] == score
    assert new["final_decision"] == expected == r["assessment"]["final_decision"]
    assert new["annual_screen"] == r["assessment"]["annual_screen"]
    if expected == "PASS":
        frag = new["assurance"]["evidence_fragility"]
        assert frag["decision_flip_count"] == 0
        assert frag["largest_single_evidence_impact"] == (9 if slug == "apple" else 18)
        assert new["assurance"]["distribution_validity"]["state"] == "IN_REFERENCE"
        assert new["assurance"]["calibration_status"] == "UNCALIBRATED"


def change(x, field, value):
    x["current"][field] = value
    e = next(e for e in x["source_map"][field] if e["fiscal_year"] == x["year"])
    e.update(
        value=value, source_text=f"{field}={value} USD", quote=f"{field}={value} USD"
    )


def test_no_signal_is_distinct_from_no_evidence():
    r = sample()
    x = r["inputs"]
    change(x, "current_assets", 230e9)
    assert run(r, False)["final_decision"] == "ABSTAIN"
    a = run(r)
    assert a["final_decision"] == "PASS" and not a["triggered_rules"]
    assert a["overall_score"] == 10
    assert a["dimensions"]["accounting"]["score"] is None
    assert len(a["decision_trace"]["paths"]) == 6
    x["source_map"]["inventory"][0]["verified"] = False
    assert run(r)["final_decision"] == "ABSTAIN"


@pytest.mark.parametrize(
    "field,value",
    [
        ("filed", "2025-06-30"),
        ("filed", "2027-07-01"),
        ("sic", 0),
        ("conflicting_facts", ["cash"]),
        ("html_sha256", None),
    ],
)
def test_unavailable_or_conflicting_reference_cannot_clear(field, value):
    r = sample()
    r["inputs"]["annual"][field] = value
    assert run(r)["final_decision"] != "PASS"


def test_reference_source_identity_issuer_exclusion_and_tail():
    assert build() == ARTIFACT.read_bytes()
    r = sample()
    ctx = filing_context(r["filing"])
    group = json.loads(ARTIFACT.read_bytes())["Manufacturing"]
    _, report = peers(dict(ctx, cik=group[0][0]), r["brief"]["checks"], "industrial")
    assert report["issuers"] == len(group) - 1
    change(r["inputs"], "current_assets", 1e16)
    a = run(r)
    assert "OUTSIDE_VALIDATED_DISTRIBUTION" in a["assurance"]["reason_codes"]
    assert a["final_decision"] != "PASS"
    r = sample()
    r["filing"]["sic"] = 7372
    with pytest.raises(ValueError, match="Annual checks"):
        verify(r, r["certificate"])


def test_debt_upper_never_imputes_a_short_borrowing():
    r = sample("microsoft")
    x = r["inputs"]

    def debt():
        return next(q for q in filing_checks(x, x["annual"]) if q["rule"] == "SOL_002")

    assert debt()["basis"] == "upper" and debt()["status"] == "clear"
    assert r["assessment"]["metrics"]["debt_to_assets"]["value"] is None
    change(x, "current_liabilities", x["current"]["total_assets"])
    assert debt()["status"] == "open"


def test_bank_cash_flow_not_industrial_and_no_comparative_substitution():
    r = sample("jpmorgan")
    assert r["assessment"]["annual_screen"]["peers"]["reason"] == "BANK"
    assert [s["rule_id"] for s in r["assessment"]["triggered_rules"]] == [
        "BANK_005",
        "BANK_006",
    ]
    x = r["inputs"]
    rows = {q["metric"]: q for q in r["brief"]["checks"]}
    assert rows["bank_net_loans_to_deposits"]["value"] == pytest.approx(
        1467664 / 2559320
    )
    assert rows["bank_return_on_assets"]["value"] == pytest.approx(
        2 * 57048 / (4424900 + 4002814)
    )
    assert rows["bank_allowance_delta"]["value"] == pytest.approx(
        25765 / (1467664 + 25765) - 24345 / (1323643 + 24345)
    )
    csv_rows = list(csv.DictReader((SAMPLES / "jpmorgan.csv").read_text().splitlines()))
    assert {v["metric"] for v in csv_rows} == set(rows)
    for key, value in (
        ("period", "2024-09-30"),
        ("document", "elsewhere"),
        ("unit", "EUR"),
        ("verified", False),
    ):
        refs = sample("jpmorgan")["inputs"]["source_map"]
        next(v for v in refs["deposits"] if v["fiscal_year"] == 2024)[key] = value
        metrics = bank_metrics(
            x["current"],
            x["previous"],
            2025,
            {k: [Evidence(**v) for v in vs] for k, vs in refs.items()},
            x["document"],
        )
        checks = bank_checks({k: vars(v) for k, v in metrics.items()})
        assert checks[1]["status"] == "open" and checks[0]["basis"] == "exact"


def test_calibration_exclusions_temporal_separation_and_event_counts():
    assert readiness()["status"] == "BLOCKED"

    def row(cik, year, partition):
        return {
            "cik": cik,
            "filing_date": f"{year}-03-31",
            "outcome_window_end": f"{year + 1}-03-31",
            "partition": partition,
        }

    a, b = row(1, 2025, "calibration"), row(2, 2027, "validation")
    cutoff = date(2028, 3, 31)
    assert split([a, b], [], cutoff) == ([a], [b])
    for other, excluded in [
        (dict(b, cik="00001"), []),
        (b, ["00002"]),
        (row(2, 2026, "validation"), []),
        (row(2, 2028, "validation"), []),
    ]:
        with pytest.raises(ValueError):
            split([a, other], excluded, cutoff)
    pytest.importorskip("scipy")
    data = [
        {"score": i % 50, "y": int((i % 50 + i // 50 * 10) % 70 >= 30)}
        for i in range(150)
    ]
    with pytest.raises(ValueError):
        fit(data[:32])
    frozen = fit(data)
    result = evaluate(
        frozen, [*data, {"score": None, "y": 1}, {"score": 23, "y": None}]
    )
    assert result["counts"]["observed"] == 151 and result["counts"]["scored"] == 150
    assert sum(b["n"] for b in result["reliability"]) == 150
