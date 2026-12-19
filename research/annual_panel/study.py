"""Retrospective issuer and time split. Never runs or advances E5."""

import gzip
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from finrisk.enterprise.fusion import hierarchical_escalation
from finrisk.outlook import eligible, features, rank
from finrisk.pipeline import FinRiskPipeline
from finrisk.sec_bulk import build_deterioration_labels
from finrisk.workspace import Excerpts
from scipy.special import logit
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from scripts.annual_calibration import REPLICATION, SOURCE_HASH, TARGET, checked

from .extract import ROOT, digest

PREDICTIONS = ROOT / "predictions.csv.gz"


def read_panel(folder, until="2026q3"):
    pins = json.loads((ROOT / "sources.json").read_bytes())
    derived = json.loads((ROOT / "derived.json").read_bytes())
    groups = defaultdict(list)
    for name, sha in pins.items():
        if name.startswith("BH") or name[:6] > until:
            continue
        path = (folder / name).with_suffix(".json.gz")
        raw = gzip.decompress(path.read_bytes())
        if hashlib.sha256(raw).hexdigest() != derived[path.name]:
            raise ValueError("Panel identity mismatch: " + name)
        for line in raw.splitlines():
            row = json.loads(line)
            row["source_hash"] = sha
            groups[row["ticker"]].append(row)
    for rows in groups.values():
        rows.sort(key=lambda r: (r["source_available_time"], r["accession"]))
    return groups


def legacy():
    return json.loads(
        gzip.decompress(checked(REPLICATION / "features.json.gz", SOURCE_HASH))
    )


def partition(cik):
    return (
        int.from_bytes(hashlib.sha256(("annual-v1/" + cik).encode()).digest(), "big")
        % 100
    )


def cohort(panel, phase):
    other = {r["cik"].zfill(10) for r in legacy()}
    low, high, start, end = {
        "train": (0, 45, "2019-01-01", "2021-12-31"),
        "cal": (45, 60, "2023-01-01", "2023-06-30"),
        "test": (60, 100, "2024-07-01", "2025-09-30"),
    }[phase]
    for cik, rows in sorted(panel.items()):
        if cik in other or not low <= partition(cik) < high:
            continue
        for r in rows:
            if "facts" not in r or not start <= r["filing_date"] <= end:
                continue
            if not r["sic"] or 6000 <= r["sic"] < 7000 or not eligible(r["facts"]):
                continue
            yield r
            if phase != "train":
                break


def label(panel, row):
    reports = panel[row["ticker"]]
    return build_deterioration_labels(
        [row],
        reports,
        [r for r in reports if "facts" in r],
        outcome_data_available_through="2026-09-30T23:59:59Z",
    )[0]


def vector(r):
    return features(r["facts"], r["previous"])


def baseline(pipeline, row):
    a = pipeline.assess(
        row["ticker"],
        row["fiscal_year"],
        row["facts"],
        row["previous"],
        entity_type="industrial" if 2000 <= row["sic"] < 4000 else "non_manufacturer",
    )
    return hierarchical_escalation(
        {k: v["score"] for k, v in a.dimensions.items()},
        a.evidence_coverage,
        a.confidence,
        pipeline.decision_policy,
    ).score


def array(rows, medians=None):
    x = np.array([list(vector(r).values()) for r in rows], dtype=float)
    if medians is None:
        medians = np.nanmedian(x, axis=0)
    return np.where(np.isnan(x), medians, x), medians


def export(model, keys, medians, x):
    """Export data, never executable serialized estimator objects."""
    trees = []
    for estimator in model.estimators_[:, 0]:
        tree = estimator.tree_
        trees.append(
            [
                [
                    int(tree.feature[i]),
                    float(tree.threshold[i]),
                    int(tree.children_left[i]),
                    int(tree.children_right[i]),
                    float(tree.value[i, 0, 0] * model.learning_rate),
                ]
                for i in range(tree.node_count)
            ]
        )
    offset = float(logit(model.init_.class_prior_[1]))
    return {
        "features": keys,
        "medians": medians.tolist(),
        "offset": offset,
        "trees": trees,
        "reference": sorted(model.decision_function(x).tolist()),
    }


def fit(folder):
    panel = read_panel(folder, "2022q4")
    training = list(cohort(panel, "train"))
    issuers = sorted({r["ticker"] for r in training})
    (folder / "training_ciks.txt").write_text(
        "\n".join(issuers) + "\n", encoding="ascii"
    )
    y = [label(panel, r)[TARGET] for r in training]
    rows = [r for r, v in zip(training, y, strict=True) if v is not None]
    y = np.array([v for v in y if v is not None])
    x, medians = array(rows)
    tree = GradientBoostingClassifier(
        n_estimators=120,
        learning_rate=0.045,
        max_depth=2,
        min_samples_leaf=32,
        random_state=51,
    ).fit(x, y)
    linear = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(
        x, y
    )
    model = export(tree, list(vector(rows[0])), medians, x)
    model["training"] = {
        "eligible": len(training),
        "verified": len(y),
        "events": int(y.sum()),
        "issuers": len({r["ticker"] for r in rows}),
    }
    print(model["training"], flush=True)
    return model, tree, linear


def predict(folder):
    import csv
    import io

    import sklearn

    model, tree, linear = fit(folder)
    model["sklearn"] = sklearn.__version__
    raw = (json.dumps(model, separators=(",", ":"), allow_nan=False) + "\n").encode()
    (folder / "outlook.json").write_bytes(raw)
    print("model", hashlib.sha256(raw).hexdigest(), flush=True)
    panel = read_panel(folder, "2025q3")
    pipeline = FinRiskPipeline(provider=Excerpts(None))
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        ["partition", "cik", "accession", "filed", "margin", "linear", "rules"]
    )
    for phase in ("cal", "test"):
        rows = list(cohort(panel, phase))
        x, _ = array(rows, model["medians"])
        scores = tree.decision_function(x)
        portable = [rank(vector(r), model)[0] for r in rows]
        np.testing.assert_allclose(portable, scores, rtol=0, atol=1e-12)
        for r, s, l in zip(rows, portable, linear.decision_function(x), strict=True):
            writer.writerow(
                [
                    phase,
                    r["ticker"],
                    r["accession"],
                    r["filing_date"],
                    s,
                    l,
                    baseline(pipeline, r),
                ]
            )
        print(phase, len(rows), flush=True)
    path = folder / PREDICTIONS.name
    path.write_bytes(gzip.compress(buf.getvalue().encode(), mtime=0))
    print("predictions", digest(path))


if __name__ == "__main__":
    predict(Path(sys.argv[1]))
