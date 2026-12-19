"""Offline audit using the published rows, independent of the training code."""

import csv
import gzip
import hashlib
import json
from itertools import product
from pathlib import Path

import pytest
from finrisk.industry import PANEL_HASH, PEER_HASH, distribution, packed, peers
from finrisk.outlook import MODEL_SHA, features, model, outlook, rank
from finrisk.regulatory import REG_HASH, regulatory
from sklearn.metrics import average_precision_score, roc_auc_score

from research.annual_panel.evaluate import missing_bounds
from research.annual_panel.study import legacy, partition
from scripts.annual_calibration import historical_panel_ciks
from scripts.verify_online import verify

ROOT = Path("research/annual_panel")
FRONT = Path("frontend")
RESULTS = json.loads((ROOT / "results.json").read_bytes())


def record(slug):
    return json.loads((FRONT / "public/examples" / (slug + ".json")).read_bytes())


def rows(name, digest):
    path = ROOT / (name + ".csv.gz")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    with gzip.open(path, "rt") as f:
        return list(csv.DictReader(f))


def test_public_replay_denominators_separation_and_auc():
    assert json.loads((FRONT / "lib/validation.json").read_bytes()) == RESULTS
    assert (
        RESULTS["scope"] == "RETROSPECTIVE_ONLY"
        and "withheld" in RESULTS["calibration"]
    )
    assert (
        hashlib.sha256((ROOT / "sources.json").read_bytes()).hexdigest() == PANEL_HASH
    )
    outcomes = rows(
        "labels", "26e1084390bfa78e792ca29225ea3d92a51663a4bb8222dd1bf40792f3bd0962"
    )
    predictions = rows("predictions", RESULTS["prediction_sha256"])
    development = historical_panel_ciks()
    training = set((ROOT / "training_ciks.txt").read_text().splitlines())
    assert len(training) == 1522 and all(partition(c) < 45 for c in training)
    seen = {r["cik"].zfill(10) for r in legacy()}
    assert not seen & training
    seen.update(training)
    test = []
    calibration = []
    for p, y in zip(predictions, outcomes, strict=True):
        assert all(p[k] == y[k] for k in ("partition", "cik", "accession"))
        cik = p["cik"]
        assert cik not in seen and int(cik) in development
        seen.add(cik)
        assert (y["y"] != "") == (y["status"] == "VERIFIED")
        if p["partition"] == "cal":
            assert (
                45 <= partition(cik) < 60 and "2023-01-01" <= p["filed"] <= "2023-06-30"
            )
            calibration.append(y)
        else:
            assert p["partition"] == "test" and partition(cik) >= 60
            assert "2024-07-01" <= p["filed"] <= "2025-09-30"
            test.append({**p, **y, "y": int(y["y"]) if y["y"] else None})
        if y["annual_source"]:
            assert (
                y["annual_source"] != p["accession"]
                and y["available"][:10] > p["filed"]
            )
            values = [v.split("=")[1] for v in y["conditions"].split("|")]
            assert len(values) == 5
            expected = (
                "1"
                if values.count("TRUE") >= 2
                else "0"
                if values.count("FALSE") >= 4
                else ""
            )
            assert y["y"] == expected
    assert len(calibration) == 333 and sum(bool(y["y"]) for y in calibration) == 92
    assert len(test) == 823
    assert missing_bounds(test) == pytest.approx(
        RESULTS["post_hoc_binary_completion_auc_bounds"]
    )
    verified = [r for r in test if r["y"] is not None]
    for key, sample in {
        "test": verified,
        "paired": [r for r in verified if r["rules"]],
        "complete_components": [r for r in verified if r["complete"] == "True"],
    }.items():
        result = RESULTS[key]
        y = [r["y"] for r in sample]
        assert (len(sample), sum(y)) == (result["n"], result["events"])
        for field in ("linear", "margin", "rules"):
            if field in result:
                x = [float(r[field]) for r in sample]
                assert roc_auc_score(y, x) == pytest.approx(result[field]["auc"])
                assert average_precision_score(y, x) == pytest.approx(
                    result[field]["average_precision"]
                )


def test_completion_bounds_agree_with_all_assignments_including_ties():
    x = [1, 3, 2, 1, 4]
    rows = [
        {"margin": v, "y": y} for v, y in zip(x, [1, 0, None, None, None], strict=True)
    ]
    values = [roc_auc_score([1, 0, *ys], x) for ys in product([0, 1], repeat=3)]
    assert missing_bounds(rows) == pytest.approx([min(values), max(values)])


@pytest.mark.parametrize(
    "name,pct", [("apple", 1.1), ("microsoft", 4.7), ("home-depot", 14.1)]
)
def test_portable_tree_reconstruction_and_separate_authority(name, pct):
    r = record(name)
    x = r["inputs"]
    ctx = x["annual"]
    forecast = outlook(x, ctx)
    assert forecast == r["assessment"]["annual_screen"]["outlook"]
    assert forecast["model_sha256"] == MODEL_SHA
    assert forecast["percentile"] == pct and forecast["reference_n"] == 1220
    assert "probability" not in forecast
    fitted = model()
    roots = fitted["offset"] + sum(t[0][-1] for t in fitted["trees"])
    assert roots + sum(forecast["contributions"].values()) == pytest.approx(
        forecast["margin"]
    )
    assert verify(r, r["certificate"])
    assert outlook(x, dict(ctx, conflicting_facts=["net_income"])) is None
    assert outlook(x, dict(ctx, filed="2020-01-10")) is None
    assert outlook(x, dict(ctx, sic=6021)) is None
    assert outlook(x, dict(ctx, html_sha256="")) is None
    x["current"]["total_assets"] += 1
    assert outlook(x, ctx) is None


def test_undefined_growth_and_independent_rank_of_missing_values():
    m = model()
    v = features({"total_assets": 1, "net_income": -10, "revenue": 0}, {"revenue": 0})
    assert v["profit"] == -10 and v["margin"] is None and v["sales_growth"] is None
    explicit = {
        k: median if v[k] is None else v[k]
        for k, median in zip(m["features"], m["medians"], strict=True)
    }
    assert rank(v, m) == rank(explicit, m)


def test_parent_identity_assets_prior_and_regulatory_peers():
    r = record("jpmorgan")
    x = r["inputs"]
    ctx = x["annual"]
    reg = regulatory(x, ctx)
    assert reg == r["assessment"]["annual_screen"]["regulatory"]
    assert reg["rssd"] == 1039502 and not outlook(x, ctx)
    assert r["assessment"]["final_decision"] == "REVIEW"
    assert verify(r, r["certificate"])
    assert reg["metrics"]["BHCAP793"] == pytest.approx(
        {
            "value": 14.5567,
            "prior": 15.6768,
            "n": 338,
            "median": 12.4363,
            "rank": 265 / 338,
        }
    )
    data = packed("regulatory", REG_HASH)
    assert [len(t["issuers"]) for t in data.values()] == [151, 138]
    for field, wrong in {
        "period": "2022-12-31",
        "cik": "0000070858",
        "accession": "wrong",
        "html_sha256": "",
        "conflicting_facts": ["total_assets"],
    }.items():
        assert regulatory(x, dict(ctx, **{field: wrong})) is None
    amount = x["current"]["total_assets"] + 1_000_000
    x["current"]["total_assets"] = amount
    for e in x["source_map"]["total_assets"]:
        if e["period"] == ctx["period"]:
            e["value"] = amount
    assert regulatory(x, ctx) is None


def test_sic_support_is_not_pooled_or_inflated():
    groups = packed("peers", PEER_HASH)
    assert len(groups) == 8 and sum(map(len, groups.values())) == 4850
    assert distribution([1, 2, 2, 3], 2)["rank"] == 0.5
    r = record("apple")
    usable = set()
    for sic in (100, 1000, 1500, 2000, 4000, 5000, 5200, 7000):
        ctx = dict(r["inputs"]["annual"], sic=sic, cik="9999999999")
        reference, report = peers(ctx, r["brief"]["checks"], "industrial")
        assert len(report["metrics"]) == 4
        if reference:
            usable.add(report["sector"])
        else:
            assert report["reason"] == "SMALL_GROUP"
            assert any(v["bounds"] is None for v in report["metrics"].values())
    assert usable == {
        "Mining",
        "Manufacturing",
        "Transportation_Utilities",
        "Retail",
        "Services",
    }
    assert r["assessment"]["annual_screen"]["peers"]["issuers"] == 2465
    with pytest.raises(ValueError, match="identity"):
        packed("peers", "wrong")
