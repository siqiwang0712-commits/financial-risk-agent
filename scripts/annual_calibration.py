"""Offline calibration candidate. Neither path grants product authority."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from datetime import date
from pathlib import Path

from finrisk.e4_core import PREVIOUS_270_SHA256, verify_previous_270
from finrisk.industry import SOURCE_HASH

ROOT = Path(__file__).resolve().parents[1]
REPLICATION = ROOT / "research/e4_statistical_audit/replication"
LABEL_HASH = "15acb5d1a89f60deb212c8dc17cfb423942a37e7b9c403d98a047ba7ae99bab2"
TARGET = "financial_deterioration_12m"
METHOD = "platt-positive-ridge1-x50/25-clip1e-6-bins10-v1"


def checked(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unrecognized {path.name}")
    return data


def readiness():
    from research.e5.harness import e5_harness as harness

    config = json.loads((ROOT / "research/e5/experiment_config.json").read_bytes())
    previous = ROOT / "research/e4/_cache/previous_270.json"
    missing = []
    if not previous.exists():
        missing.append("previous_270.json / sha256 " + PREVIOUS_270_SHA256)
    else:
        verify_previous_270(previous)
    if not (
        config["governance"]["protocol_freeze_allowed"]
        and config["authoritative_protocol"]["status"] == "FROZEN"
    ):
        missing.append("approved protocol")
    manifests = harness.load_manifests(harness.DEFAULT_STAGE_DIR)
    missing.extend(s.name for s in harness.STAGES[:7] if s.name not in manifests)
    if manifests and not harness.verify().ok:
        missing.append("valid manifest chain")
    return {
        "status": "BLOCKED" if missing else "AWAITING_DESIGN_REVIEW",
        "missing": missing,
        "calibration": "UNCALIBRATED",
        "automation_allowed": False,
    }


def split(rows, excluded, cutoff):
    """Check design before passing labels to either stage. No repeated issuers."""
    seen = set(map(int, excluded))
    parts = {"calibration": [], "validation": []}
    for row in rows:
        cik = int(row["cik"])
        if cik <= 0 or cik in seen:
            raise ValueError("Invalid or overlapping issuer")
        seen.add(cik)
        t = date.fromisoformat(row["filing_date"])
        end = date.fromisoformat(row["outcome_window_end"][:10])
        if (end - t).days not in (365, 366) or end > cutoff:
            raise ValueError("Immature outcome window")
        parts[row["partition"]].append(row)
    train, test = parts.values()
    if (
        not train
        or not test
        or max(r["outcome_window_end"][:10] for r in train)
        >= min(r["filing_date"] for r in test)
    ):
        raise ValueError("Overlapping or missing windows")
    return train, test


def sample(rows):
    import numpy as np

    observed = [r for r in rows if r["y"] is not None]
    scored = [r for r in observed if r["score"] is not None]
    x = np.asarray([r["score"] for r in scored], float)
    y = np.asarray([r["y"] for r in scored], float)
    if not (np.isfinite(x) & (x >= 0) & (x <= 100) & np.isin(y, [0, 1])).all():
        raise ValueError("Invalid score or label")
    if min(sum(y), len(y) - sum(y)) < 30 or len(x) < 100:
        raise ValueError("Insufficient observations or events")
    return (
        (x - 50) / 25,
        y,
        {
            "enrolled": len(rows),
            "observed": len(observed),
            "scored": len(y),
            "events": int(sum(y)),
            "coverage_observed": len(y) / len(observed),
        },
    )


def fit(rows):
    """Only calibration labels are accepted. The result can be pinned before validation."""
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import expit

    x, y, counts = sample(rows)

    def objective(theta):
        a, b = theta
        z = a + b * x
        residual = expit(z) - y
        return np.sum(np.logaddexp(0, z) - y * z) + b * b / 2, [
            residual.sum(),
            residual @ x + b,
        ]

    model = minimize(objective, [0.0, 1.0], jac=True, bounds=[(None, None), (0, None)])
    if not model.success:
        raise ValueError("Fit did not converge")
    return {
        "method": METHOD,
        "intercept": float(model.x[0]),
        "slope": float(model.x[1]),
        "prevalence": float(y.mean()),
        "counts": counts,
    }


def evaluate(frozen, rows):
    import numpy as np
    from scipy.optimize import brentq, root
    from scipy.special import expit, logit
    from scipy.stats import rankdata

    if frozen["method"] != METHOD:
        raise ValueError("Calibration design mismatch")
    x, y, counts = sample(rows)
    p = np.clip(expit(frozen["intercept"] + frozen["slope"] * x), 1e-6, 1 - 1e-6)
    z = logit(p)
    offset = brentq(lambda a: (expit(a + z) - y).sum(), -40, 40)

    def gradient(theta):
        residual = expit(theta[0] + theta[1] * z) - y
        return [residual.sum(), residual @ z]

    slope = root(gradient, [0.0, 1.0])
    bins = (p * 10).astype(int)
    reliability = []
    for i in range(10):
        take = bins == i
        if take.any():
            reliability.append(
                {
                    "bin": i,
                    "n": int(take.sum()),
                    "mean": float(p[take].mean()),
                    "observed": float(y[take].mean()),
                }
            )
    loss = (p - y) ** 2
    baseline = (frozen["prevalence"] - y) ** 2
    rng = np.random.default_rng(20261220)
    idx = rng.integers(len(y), size=(2000, len(y)))

    def interval(values):
        return np.quantile(values[idx].mean(axis=1), [0.025, 0.975]).tolist()

    n = y.sum()
    return {
        "counts": counts,
        "calibration_intercept_offset": offset,
        "slope": float(slope.x[1]) if slope.success and np.ptp(z) > 1e-8 else None,
        "raw_auc": float((rankdata(x) @ y - n * (n + 1) / 2) / (n * (len(y) - n))),
        "brier": float(loss.mean()),
        "constant_brier": float(baseline.mean()),
        "brier_ci95": interval(loss),
        "paired_brier_difference_ci95": interval(loss - baseline),
        "ece": sum(b["n"] * abs(b["mean"] - b["observed"]) for b in reliability)
        / len(y),
        "reliability": reliability,
    }


def development():
    """Historical E4 numeric sensitivity analysis. Windows overlap by construction."""
    from finrisk.enterprise.fusion import hierarchical_escalation
    from finrisk.pipeline import FinRiskPipeline
    from finrisk.workspace import Excerpts

    features = json.loads(
        gzip.decompress(checked(REPLICATION / "features.json.gz", SOURCE_HASH))
    )
    outcomes = {
        o["observation_id"]: o
        for o in json.loads(checked(REPLICATION / "outcomes.json", LABEL_HASH))
    }
    pipeline = FinRiskPipeline(provider=Excerpts(None))
    earlier, later = [], []
    if len({int(r["cik"]) for r in features}) != len(features):
        raise ValueError("Repeated issuer")
    for r in features:
        o = outcomes[r["observation_id"]]
        y = o[TARGET] if o["label_status"] == "VERIFIED" else None
        score = None
        if y is not None:
            a = pipeline.assess(
                r["masked_company_id"],
                r["fiscal_year"],
                r["current"],
                r["previous"],
                entity_type="industrial"
                if r["sector"] == "Manufacturing"
                else "non_manufacturer",
            )
            score = hierarchical_escalation(
                {k: v["score"] for k, v in a.dimensions.items()},
                a.evidence_coverage,
                a.confidence,
                pipeline.decision_policy,
            ).score
        (earlier if r["filing_date"] < "2025-03-01" else later).append(
            {"y": y, "score": score}
        )
    model = fit(earlier)
    return {
        "status": "E4_DEVELOPMENT_ONLY",
        "endpoint": TARGET,
        "split": "2025-03-01",
        "overlapping_windows": True,
        "independent_validation": False,
        "source_sha256": SOURCE_HASH,
        "labels_sha256": LABEL_HASH,
        "fit": model,
        "later": evaluate(model, later),
    }


def historical_panel_ciks():
    """Exclude every issuer used for development, including unlabeled candidates."""
    from finrisk.industry import PEER_HASH, packed
    from finrisk.regulatory import REG_HASH

    panel = ROOT / "research/annual_panel"
    training = checked(
        panel / "training_ciks.txt",
        "d2718cdc451f6383a9c2d853655e891bc40128b5fbc9e83dbeb05ba0b5e2bc33",
    )
    predicted = checked(
        panel / "predictions.csv.gz",
        "f101f50a9be489b2fa26f237c5fb47cc6d591660e2686cc3dd0fca08f87b5904",
    )
    ciks = set(map(int, training.splitlines()))
    ciks.update(
        int(r["cik"])
        for r in csv.DictReader(io.StringIO(gzip.decompress(predicted).decode()))
    )
    ciks.update(r[0] for group in packed("peers", PEER_HASH).values() for r in group)
    ciks.update(
        int(c)
        for table in packed("regulatory", REG_HASH).values()
        for c in table["issuers"]
    )
    return ciks


def independent():
    """Replay an approved manifest chain. Refuse any unfrozen input or fit."""
    from research.e5.harness import e5_harness as harness

    gate = readiness()
    if gate["missing"]:
        return gate
    manifests = harness.load_manifests(harness.DEFAULT_STAGE_DIR)

    def read(stage, role):
        (item,) = [a for a in manifests[stage]["artifacts"] if a["role"] == role]
        return json.loads(checked(ROOT / item["path"], item["sha256"]))

    design = read("protocol", "annual_design")
    if design["method"] != METHOD or design["target"] != TARGET:
        raise ValueError("Unapproved endpoint or method")
    if (
        manifests["cohort-freeze"]["cohort_disjointness"]["historical_disjointness"]
        != "PROVEN"
    ):
        raise ValueError("Historical disjointness not established")
    cutoff = date.fromisoformat(design["observed_through"])
    if cutoff > date.fromisoformat(manifests["outcome-unlock"]["created_at_utc"][:10]):
        raise ValueError("Future observation cutoff")
    e4 = json.loads(
        gzip.decompress(checked(REPLICATION / "features.json.gz", SOURCE_HASH))
    )
    previous = json.loads(
        checked(ROOT / "research/e4/_cache/previous_270.json", PREVIOUS_270_SHA256)
    )
    cohort = read("cohort-freeze", "annual_partitions")
    excluded = historical_panel_ciks() | {int(r["cik"]) for r in e4 + previous}
    train, test = split(cohort, excluded, cutoff)
    predictions = read("prediction-freeze", "annual_scores")
    ids = {r["observation_id"] for r in cohort}
    if len(ids) != len(cohort) or set(predictions) != ids:
        raise ValueError("Incomplete frozen predictions")

    def labeled(rows, role):
        labels = read("outcome-unlock", role)
        if set(labels) != {r["observation_id"] for r in rows}:
            raise ValueError("Label partition mismatch")
        result = []
        for r in rows:
            key = r["observation_id"]
            label = labels[key]
            y = label[TARGET]
            if y is not None:
                available = date.fromisoformat(label["outcome_available_at"][:10])
                if (
                    label["label_status"] != "VERIFIED"
                    or not r["filing_date"]
                    < str(available)
                    <= r["outcome_window_end"][:10]
                ):
                    raise ValueError("Unverified or out-of-window label")
            result.append({"y": y, "score": predictions[key]})
        return result

    fitted = fit(labeled(train, "annual_calibration_labels"))
    frozen = read("adjudication-freeze", "annual_frozen_fit")
    if fitted != frozen:
        raise ValueError("Fit differs from pinned calibration parameters")
    return {
        "status": "RESEARCH_REPLAY_ONLY",
        "automation_allowed": False,
        "fit": fitted,
        "validation": evaluate(frozen, labeled(test, "annual_validation_labels")),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--development", action="store_true")
    mode.add_argument("--independent", action="store_true")
    args = parser.parse_args()
    result = (
        development()
        if args.development
        else independent()
        if args.independent
        else readiness()
    )
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return (
        0 if result["status"] in ("RESEARCH_REPLAY_ONLY", "E4_DEVELOPMENT_ONLY") else 2
    )


if __name__ == "__main__":
    raise SystemExit(main())
