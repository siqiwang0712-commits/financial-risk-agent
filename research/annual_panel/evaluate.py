"""Evaluate the locked predictions. No model selection in this stage."""

import csv
import gzip
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from finrisk.outlook import model, rank
from finrisk.pipeline import FinRiskPipeline
from finrisk.workspace import Excerpts
from scipy.special import expit
from scipy.stats import rankdata
from sklearn.metrics import average_precision_score

from scripts.annual_calibration import (
    LABEL_HASH,
    REPLICATION,
    TARGET,
    checked,
    evaluate,
    fit,
)

from .study import PREDICTIONS, baseline, cohort, label, legacy, read_panel, vector

PIN = "f101f50a9be489b2fa26f237c5fb47cc6d591660e2686cc3dd0fca08f87b5904"


def auc(y, x):
    n = y.sum(axis=-1)
    return ((y * rankdata(x, axis=-1)).sum(axis=-1) - n * (n + 1) / 2) / (
        n * (y.shape[-1] - n)
    )


def missing_bounds(rows):
    """Sharp empirical AUC range over binary completions of unlabeled cases."""
    ranks = rankdata([float(r["margin"]) for r in rows])
    known = [v for v, r in zip(ranks, rows, strict=True) if r["y"] == 1]
    unknown = sorted(v for v, r in zip(ranks, rows, strict=True) if r["y"] is None)

    # With k missing positives, the worst and best rank sums use the k lowest
    # and highest unlabeled ranks respectively. Midranks allow arbitrary ties.
    def curve(order):
        n = len(known) + np.arange(len(unknown) + 1)
        total = sum(known) + np.cumsum([0.0, *order])
        valid = (n > 0) & (n < len(rows))
        n = n[valid]
        return (total[valid] - n * (n + 1) / 2) / (n * (len(rows) - n))

    return [float(min(curve(unknown))), float(max(curve(reversed(unknown))))]


def metrics(rows, columns):
    y = np.asarray([r["y"] for r in rows])
    result = {"n": len(y), "events": int(y.sum())}
    if len(set(y)) < 2:
        return result
    index = np.random.default_rng(51).integers(len(y), size=(2000, len(y)))
    index = index[(y[index].max(axis=1) != y[index].min(axis=1))]
    sims = {}

    def ci(x):
        return np.quantile(x, [0.025, 0.975]).tolist()

    for key in columns:
        x = np.asarray([float(r[key]) for r in rows])
        sim = auc(y[index], x[index])
        sims[key] = sim
        k = (len(y) + 4) // 5
        top = y[np.argsort(-x, kind="stable")[:k]]
        result[key] = {
            "auc": float(auc(y, x)),
            "ci": ci(sim),
            "average_precision": float(average_precision_score(y, x)),
            "top_n": k,
            "top_events": int(top.sum()),
            "top_rate": float(top.mean()),
        }
    for key in columns[1:]:
        result["auc_difference_vs_" + key] = {
            "delta": result["margin"]["auc"] - result[key]["auc"],
            "ci": ci(sims["margin"] - sims[key]),
        }
    return result


def evaluate_locked(folder):
    raw = gzip.decompress(checked(PREDICTIONS, PIN))
    predictions = {
        row["accession"]: row for row in csv.DictReader(io.StringIO(raw.decode()))
    }
    panel = read_panel(folder)
    samples = defaultdict(list)
    seen = set()
    for phase in ("cal", "test"):
        for r in cohort(panel, phase):
            p = predictions.pop(r["accession"])
            cik = r["ticker"]
            if (
                p["cik"] != cik
                or cik in seen
                or p["partition"] != phase
                or float(p["margin"]) != rank(vector(r), model())[0]
            ):
                raise ValueError("Prediction/row mismatch")
            seen.add(cik)
            obs = label(panel, r)
            samples[phase].append(
                {
                    **p,
                    "y": obs[TARGET],
                    "status": obs["label_status"],
                    "annual_source": obs.get("outcome_source_observation"),
                    "available": obs.get("outcome_available_at"),
                    "cash_sources": "|".join(obs.get("fcf_outcome_sources", [])),
                    "conditions": "|".join(
                        f"{k}={v}"
                        for k, v in sorted(obs.get("condition_statuses", {}).items())
                    ),
                    "complete": obs.get("unknown_conditions") == [],
                    "score": 100 * expit(float(p["margin"])),
                }
            )
    if predictions:
        raise ValueError("Missing observations")
    audit = io.StringIO(newline="")
    writer = csv.DictWriter(
        audit,
        fieldnames=[
            "partition",
            "cik",
            "accession",
            "y",
            "status",
            "complete",
            "annual_source",
            "available",
            "cash_sources",
            "conditions",
        ],
        extrasaction="ignore",
        lineterminator="\n",
    )
    writer.writeheader()
    for records in samples.values():
        writer.writerows(records)
    (folder / "labels.csv.gz").write_bytes(
        gzip.compress(audit.getvalue().encode(), mtime=0)
    )
    result = {
        "prediction_sha256": PIN,
        "training": model()["training"],
        "scope": "RETROSPECTIVE_ONLY",
        "labels": {
            k: dict(Counter(r["status"] for r in v)) for k, v in samples.items()
        },
    }
    test = [p for p in samples["test"] if p["y"] is not None]
    result["post_hoc_binary_completion_auc_bounds"] = missing_bounds(samples["test"])
    result["test"] = metrics(test, ["margin", "linear"])
    result["paired"] = metrics(
        [p for p in test if p["rules"]], ["margin", "linear", "rules"]
    )
    result["complete_components"] = metrics(
        [p for p in test if p["complete"]], ["margin", "linear"]
    )
    try:
        calibration = fit(samples["cal"])
        result["calibration"] = {
            "fit": calibration,
            "test": evaluate(calibration, samples["test"]),
        }
    except ValueError as exc:
        result["calibration"] = {"withheld": str(exc)}
    return result


def exposed():
    pipeline = FinRiskPipeline(provider=Excerpts(None))
    labels = {
        r["observation_id"]: r
        for r in json.loads(checked(REPLICATION / "outcomes.json", LABEL_HASH))
    }
    late = []
    for r in legacy():
        y = labels[r["observation_id"]]
        if y["label_status"] != "VERIFIED" or r["filing_date"] < "2025-03-01":
            continue
        record = {
            **r,
            "facts": r["current"],
            "ticker": r["masked_company_id"],
            "sic": int(r["sic"]),
        }
        score = baseline(pipeline, record)
        if score is not None:
            late.append(
                {
                    "y": y[TARGET],
                    "rules": score,
                    "margin": rank(vector(record), model())[0],
                }
            )
    return metrics(late, ["margin", "rules"])


def main(folder):
    result = evaluate_locked(folder)
    result["exposed_e4_late"] = exposed()
    print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
