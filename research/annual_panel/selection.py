"""Post-hoc review queues from locked predictions. Unknown outcomes stay unknown."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINS = {
    "predictions": "f101f50a9be489b2fa26f237c5fb47cc6d591660e2686cc3dd0fca08f87b5904",
    "labels": "26e1084390bfa78e792ca29225ea3d92a51663a4bb8222dd1bf40792f3bd0962",
}
BUDGETS = (20, 50, 100, 165)
MODELS = ("margin", "linear")


def load(name):
    raw = (ROOT / (name + ".csv.gz")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[name]:
        raise ValueError("Unexpected archive revision: " + name)
    return csv.DictReader(io.StringIO(gzip.decompress(raw).decode()))


def join(predictions, labels):
    seen = set()
    for p, y in zip(predictions, labels, strict=True):
        if (
            any(p[k] != y[k] for k in ("cik", "accession", "partition"))
            or p["cik"] in seen
        ):
            raise ValueError("Unpaired or duplicate issuer")
        seen.add(p["cik"])
        if p["partition"] == "cal":
            continue
        if p["partition"] != "test" or not all(
            math.isfinite(float(p[k])) for k in MODELS
        ):
            raise ValueError("Invalid partition or score")
        if y["y"] not in {
            "VERIFIED": ("0", "1"),
            "INSUFFICIENT_DATA": ("",),
            "REQUIRES_HUMAN_REVIEW": ("",),
        }.get(y["status"], ()):
            raise ValueError("Inconsistent outcome")
        yield {**p, **y}


def counts(rows):
    ys = Counter(r["y"] for r in rows)
    n = len(rows)
    return {
        "n": n,
        "events": ys["1"],
        "non_events": ys["0"],
        "unknown": ys[""],
        "insufficient": sum(r["status"] == "INSUFFICIENT_DATA" for r in rows),
        "ambiguous": sum(r["status"] == "REQUIRES_HUMAN_REVIEW" for r in rows),
        "coverage": (n - ys[""]) / n if n else None,
    }


def queue(ordered, k):
    top, rest = counts(ordered[:k]), counts(ordered[k:])
    hits, unknown = top["events"], top["unknown"]
    events = hits + rest["events"]
    # Sharp bounds under arbitrary binary completion, including unknowns outside K.
    return {
        **top,
        "precision_bounds": [hits / k, (hits + unknown) / k],
        "recall_bounds": [
            hits / (events + rest["unknown"]),
            (hits + unknown) / (events + unknown),
        ]
        if events
        else None,
    }


def compare(tree, linear, k):
    a, b = ({r["cik"]: r for r in rows[:k]} for rows in (tree, linear))
    left = counts([a[i] for i in a.keys() - b.keys()])
    right = counts([b[i] for i in b.keys() - a.keys()])
    # Shared issuers cancel even when their outcome is unknown.
    diff = left["events"] - right["events"]
    return {
        "k": k,
        "shared": len(a.keys() & b.keys()),
        "tree_minus_linear_event_bounds": [
            diff - right["unknown"],
            diff + left["unknown"],
        ],
    }


def study():
    rows = list(join(load("predictions"), load("labels")))
    if len(rows) != 823:
        raise ValueError("Unexpected cohort")
    orders = {key: sorted(rows, key=lambda r: -float(r[key])) for key in MODELS}
    result = {
        "scope": "POST_HOC_FULL_HOLDOUT",
        "sha256": PINS,
        "all": counts(rows),
        "paired": [compare(*orders.values(), k) for k in BUDGETS],
        "by_filing_half": {},
    }
    for key, ordered in orders.items():
        verified = [r for r in ordered if r["y"]]
        size = math.ceil(len(rows) / 5)
        result[key] = {
            "verified_first": counts(verified[: math.ceil(len(verified) / 5)]),
            "bands": [
                dict(start=i + 1, **counts(ordered[i : i + size]))
                for i in range(0, len(rows), size)
            ],
            "queues": [queue(ordered, k) for k in BUDGETS],
        }

    def half(row):
        filed = row["filed"]
        return filed[:4] + ("H1" if filed[5:7] <= "06" else "H2")

    for h in sorted({half(r) for r in rows}):
        result["by_filing_half"][h] = counts([r for r in rows if half(r) == h])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Refresh research and browser summaries"
    )
    args = parser.parse_args()
    data = study()
    if args.write:
        for path in (
            ROOT / "selection.json",
            ROOT.parents[1] / "frontend/lib/selection.json",
        ):
            path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    else:
        print(json.dumps(data, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
