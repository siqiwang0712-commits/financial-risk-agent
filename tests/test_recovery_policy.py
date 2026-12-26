import copy
import csv
import json
from decimal import Decimal

import pytest
from finrisk.recovery_policy import Estimate, History, Observation, Session
from finrisk.review_plan import schedule
from finrisk.screening import BALANCE_PROOF, filing_checks

from research.annual_panel import ceiling, followup, primary


@pytest.mark.parametrize("durable", [True, False])
def test_first_observation_freezes_cost_and_success_per_scope(durable, tmp_path):
    path = tmp_path / "local.sqlite" if durable else None
    db = History(path)
    learn = Session(db)
    filing = {
        "accession": "private-accession",
        "conflicting_facts": [],
        "period": "2025-12-31",
        "acquisition": [
            {"field": "inventory", "status": "VERIFIED"},
            {"field": "revenue", "status": "MISMATCH"},
        ],
    }
    learn.start(filing, False)
    learn.costs.update(inventory=210, revenue=6500)
    gain = {
        "final_decision": "FLAG",
        "final_sensitivity": {
            "trials": [
                {
                    "inputs": ["inventory"],
                    "periods": [filing["period"]],
                    "final_decision": "REVIEW",
                    "final_decision_impact": True,
                }
            ]
        },
    }
    learn.finish(filing, gain)
    learn.costs["inventory"] = 1
    learn.finish(filing, {"final_decision": "REVIEW"})
    assert not learn.estimates
    if durable:
        assert b"private-accession" not in path.read_bytes()
        db = History(path)
    s = Session(db)
    s.start(filing, False)
    assert not s.estimates
    s.start({"accession": "different"}, True)
    assert not s.estimates
    s.start({"accession": "different"}, False)
    assert s.estimates == {
        "inventory": Estimate(1, 1, 1, 210),
        "revenue": Estimate(1, 0, 0, 5000),
    }
    assert s.rank(s.estimates) == ({}, {})


def test_adaptive_ranking_never_trades_coverage_for_cost():
    session = Session()
    options = ["x", "y"]
    session.estimates = {"x": Estimate(10, 8, 3, 10000), "y": Estimate(10, 8, 3, 2000)}
    scores, metadata = session.rank(options)
    assert scores["y"] > scores["x"] and metadata["estimates"]["x"]["n"] == 10
    assert Estimate(10, 9, 3, 10000).score > scores["x"]
    assert Estimate(10, 8, 4, 10000).score > scores["y"]
    checks = [
        {"rule": str(i), "status": "open", "missing": [v]} for i, v in enumerate("xyx")
    ]
    assert schedule(checks[:2], 1, scores=scores)[0]["field"] == "y"
    assert schedule(checks, 1, scores=scores)[0]["field"] == "x"
    with pytest.raises(ValueError):
        Observation(0, 1, 100)
    with pytest.raises(ValueError):
        Observation(0.5, 0, 100)


def test_broken_history_does_not_change_the_report(tmp_path):
    s = Session(History(tmp_path))
    filing = {
        "accession": "a",
        "period": "2025-12-31",
        "conflicting_facts": [],
        "acquisition": [{"field": "inventory", "status": "VERIFIED"}],
    }
    s.start(filing, False)
    assert s.rank(["x", "y"]) == ({}, {})
    s.costs["inventory"] = 100
    s.finish(filing, {"final_decision": "PASS"})


def supported():
    return next(r for r in ceiling.inputs() if r["annual"]["cik"] == "0001397187")


def debt(inputs):
    return next(
        q
        for q in filing_checks(inputs, inputs["annual"])
        if q["metric"] == "debt_to_assets"
    )


def test_loss_of_every_balance_source_prevents_new_clearance():
    row = supported()
    assert debt(row)["status"] == "open"
    row["annual"]["balance_proof"] = BALANCE_PROOF
    proof = debt(row)
    assert proof["basis"] == "upper" and proof["status"] == "clear"
    assert (
        proof["value"]
        == row["current"]["total_liabilities"] / row["current"]["total_assets"]
    )
    for key in proof["bound_inputs"]:
        other = copy.deepcopy(row)
        for ref in other["source_map"][key]:
            ref["verified"] = False
        assert debt(other)["status"] == "open"
    for entity in ("bank", "financial_institution"):
        assert debt({**row, "entity_type": entity})["status"] == "open"
    row["annual"]["conflicting_facts"] = ["total_assets"]
    assert debt(row)["status"] == "open"


@pytest.mark.parametrize(
    ("liabilities", "equity", "current"),
    [(50, 50, 20), (51, 49, 12), (40, 62, 20), (40, 60, 41), (40, 60, -1)],
)
def test_inexact_identity_negative_or_near_threshold_stays_open(
    liabilities, equity, current
):
    row = supported()
    row["annual"]["balance_proof"] = BALANCE_PROOF
    for key, value in {
        "total_assets": 100,
        "total_liabilities": liabilities,
        "shareholder_equity": equity,
        "current_liabilities": current,
    }.items():
        row["current"][key] = value
        for ref in row["source_map"][key]:
            if ref["period"] == row["annual"]["period"]:
                ref["value"] = value
    assert debt(row)["status"] == "open"


def test_real_filing_paired_certificate_and_alert_invariance():
    result = ceiling.compare(supported())
    assert (result["before"], result["after"]) == ("REVIEW", "PASS")
    assert len(result["individually_necessary"].split("|")) == 4


def test_primary_facts_and_holdout_are_reproducible():
    docs = primary.read()
    generated = followup.outputs(docs)
    for path, text in generated.items():
        assert text == path.read_text()
    summary, rows = followup.report(docs)
    assert len({r["cik"] for r in rows}) == 53
    assert summary["targeted"] == {"UNKNOWN": 31, "EVENT": 1, "NON_EVENT": 2}
    assert summary["checks"] == {
        "INCREMENT_NEGATIVE": 17,
        "CUMULATIVE_ONLY": 1,
        "BALANCE_RECONCILED": 1,
    }
    assert sum(e["n"] for e in summary["estimates"].values()) == 144
    assert summary["comparison"]["learned"]["paired_n"] == 42
    assert (
        next(r for r in rows if r["cik"] == "0001807887")["follow_up"]
        == "RECONCILE_PAYABLES"
    )
    assert (
        next(r for r in rows if r["cik"] == "0002057381")["incremental_ocf_usd"]
        == "9368"
    )
    assert next(r for r in rows if r["cik"] == "0001497649")["same_day"]
    raw = json.loads((primary.ROOT / "review.json").read_text())
    assert {r["cik"] for r in rows} == {r["cik"] for r in raw["rows"] if r["evidence"]}
    docs["0001628280-26-013313"]["cik"] = "0000000000"
    with pytest.raises(ValueError, match="Source mismatch"):
        followup.report(docs)


def test_primary_evidence_rejects_conflicts_and_mixed_periods():
    docs = primary.read()
    q1 = docs["0001493152-24-036365"]
    q2 = docs["0001493152-24-050244"]
    assert primary.amount(q1, primary.OCF, (80, 100)) == Decimal(-2193611)
    assert followup.cash([q1, q2], {}) == {followup.FCF: True}
    q1["facts"].append([primary.CAPEX[0], "2024-05-01", "-1", "extra", "0"])
    assert followup.cash([q1, q2], {}) == {}
    q1["facts"][-1][1:3] = ["2024-05-02", "100"]
    assert followup.cash([q1, q2], {}) == {}
    q1["facts"].append([primary.OCF, "2024-05-01", "1", "other", "0"])
    assert primary.amount(q1, primary.OCF, (80, 100)) is None


def test_decision_ledger_is_paired():
    with (primary.ROOT / "ceiling.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(ceiling.inputs()) == 43
    assert sum(r["before"] == "REVIEW" for r in rows) == 25
    assert sum(r["after"] == "REVIEW" for r in rows) == 20
    assert all(
        r["individually_necessary"]
        for r in rows
        if r["before"] != "PASS" and r["after"] == "PASS"
    )
