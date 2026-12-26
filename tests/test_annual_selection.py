import json
from itertools import product
from pathlib import Path

import pytest

from research.annual_panel.selection import ROOT, compare, join, queue, study


def test_full_holdout_and_browser_data():
    result = study()
    for path in (ROOT / "selection.json", Path("frontend/lib/selection.json")):
        assert json.loads(path.read_bytes()) == result
    assert result["all"]["unknown"] == 556
    assert sum(h["n"] for h in result["by_filing_half"].values()) == 823
    for model, known in (
        ("margin", [16, 29, 54, 67, 101]),
        ("linear", [20, 31, 55, 80, 81]),
    ):
        assert [b["n"] - b["unknown"] for b in result[model]["bands"]] == known
        for q in result[model]["queues"]:
            assert q["events"] + q["non_events"] + q["unknown"] == q["n"]
            assert q["insufficient"] + q["ambiguous"] == q["unknown"]
    assert result["margin"]["verified_first"]["events"] == 48
    assert result["paired"][-1] == {
        "k": 165,
        "shared": 90,
        "tree_minus_linear_event_bounds": [-65, 65],
    }


def test_identification_bounds_match_exhaustive_completions():
    a = [
        {"cik": str(i), "y": y, "status": "VERIFIED" if y else "INSUFFICIENT_DATA"}
        for i, y in enumerate(["", "1", "", "0", "", ""])
    ]
    b = [a[i] for i in (0, 3, 4, 5, 1, 2)]
    precision, recall, diff = [], [], []
    for bits in product((0, 1), repeat=4):
        y = dict(zip("0245", bits, strict=True)) | {"1": 1, "3": 0}
        hits = sum(y[r["cik"]] for r in a[:3])
        precision.append(hits / 3)
        recall.append(hits / sum(y.values()))
        diff.append(hits - sum(y[r["cik"]] for r in b[:3]))
    assert queue(a, 3)["precision_bounds"] == [min(precision), max(precision)]
    assert queue(a, 3)["recall_bounds"] == [min(recall), max(recall)]
    assert compare(a, b, 3)["tree_minus_linear_event_bounds"] == [min(diff), max(diff)]


def test_reject_mispaired_data():
    p = {
        "cik": "1",
        "accession": "1",
        "partition": "test",
        "linear": "0",
        "margin": "1",
    }
    y = dict(p, y="", status="VERIFIED")
    for bad in (y, dict(y, accession="2"), dict(y, partition="cal")):
        with pytest.raises(ValueError):
            list(join([p], [bad]))
