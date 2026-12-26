import json
from pathlib import Path

import pytest
from finrisk.review_plan import allocate

from research.annual_panel import review
from scripts.review_queue import checked


def test_review_evidence_and_bounds():
    data = json.loads((review.ROOT / "review.json").read_bytes())
    assert data["archives"] == review.ARCHIVES and len(data["archives"]) == 9
    for path, text in review.outputs(data).items():
        assert text == path.read_text()
    rows = data["rows"]
    assert len(rows) == len({r["cik"] for r in rows}) == 130
    cohort = review.cohort()
    for r in rows:
        raw, side = cohort[r["cik"]]
        assert r["side"] == side and r["baseline"] == raw["accession"]
        if raw["conditions"]:
            assert r["next_annual"] == raw["annual_source"]
            assert [f["accession"] for f in r["evidence"]] == raw["cash_sources"].split(
                "|"
            )
            initial = dict(k.split("=") for k in raw["conditions"].split("|"))
            assert initial == r["initial_conditions"]
            new = review.sensitivity(initial, r["evidence"], *r["balance_sheet"])
            assert new == r["conditional_conditions"]
            assert review.resolve(new) == r["conditional"]
        else:
            assert r["conditional"] == "UNKNOWN"
            if r["route"] == "LATE":
                assert r["available"] > r["window_end"]
            elif r["route"] == "CHECK_TIMING":
                assert r["available"][:10] == raw["filed"]
            else:
                assert r["route"] == "NO_NEXT_FY_IN_ARCHIVE" and not r["next_annual"]
    summary = data["summary"]
    assert summary["routes"] == {
        route: sum(r["route"] == route for r in rows) for route in summary["routes"]
    }
    assert summary["conditional_bounds"] == [-51, 60]
    assert summary["original_bounds"] == [-65, 65]


def test_inference_can_withhold():
    row = {"flows": [[-1, "ocf", "1"], None], "ambiguous_flow": False}
    assert review.signed_flow(row)
    assert review.signed_flow(dict(row, ambiguous_flow=True)) is None
    assert review.signed_flow(dict(row, flows=[[1, "ocf", "1"], None])) is None
    assert (
        review.signed_flow(dict(row, flows=[[1, "ocf", "1"], [5, "capex", "2"]]))
        is None
    )
    unknown = {review.FCF: "UNKNOWN", review.DEBT: "UNKNOWN"}
    old = {"total_assets": 100, "total_liabilities": 10}
    assert review.sensitivity(unknown, [row], old, old) == unknown
    assert review.sensitivity(
        unknown, [row, row], old, dict(old, total_liabilities=9)
    ) == {review.FCF: "TRUE", review.DEBT: "FALSE"}
    with pytest.raises(ValueError):
        review.resolve(unknown)


def test_queue_and_duplicates():
    records = [
        json.loads(Path(f"frontend/public/examples/{n}.json").read_bytes())
        for n in ("home-depot", "apple", "jpmorgan")
    ]
    expected = allocate(records, 1)
    assert expected["complete"] == 1
    assert [r["route"] for r in expected["assigned"]] == ["RISK"]
    assert [r["route"] for r in expected["waiting"]] == ["POLICY"]
    assert expected == allocate(list(reversed(records)) * 2, 1)
    assert len(allocate(records, 0)["waiting"]) == 2
    with pytest.raises(ValueError):
        allocate(records, -1)
    root = Path("frontend/public/examples")
    with pytest.raises(ValueError):
        list(checked([(root / "apple.json", root / "microsoft.certificate.json")]))
