"""Blank human-study forms and outcome-free annotation agreement."""

import csv
import json
from collections import Counter
from pathlib import Path

FIELDS = (
    "participant",
    "case",
    "condition",
    "seconds",
    "verification_seconds",
    "decision",
    "gold_decision",
    "corrected",
    "erroneous_issue",
    "missed_material",
    "comprehension",
)
CONDITIONS = ("manual", "llm", "finrisk")


def agreement(a, b):
    if not a or a.keys() != b.keys():
        raise ValueError("align blind packets before agreement")
    na, nb = Counter(a.values()), Counter(b.values())
    match = sum(a[k] == b[k] for k in a) / len(a)
    chance = sum(na[k] * nb[k] for k in na) / len(a) ** 2
    return {
        "raw": match,
        "kappa": None if chance == 1 else (match - chance) / (1 - chance),
        "adjudicate": sorted(k for k in a if a[k] != b[k]),
    }


def review(rows):
    seen = set()
    for r in rows:
        pair = (r["participant"], r["case"])
        if (
            pair in seen
            or not all(pair)
            or set(r) != set(FIELDS)
            or r["condition"] not in CONDITIONS
            or not 0 <= float(r["verification_seconds"]) <= float(r["seconds"]) < 86400
            or any(r[k] not in {"0", "1"} for k in ("corrected", "erroneous_issue"))
            or not 0 <= int(r["comprehension"]) <= 5
            or int(r["missed_material"]) < 0
            or not r["decision"]
            or not r["gold_decision"]
        ):
            raise ValueError("invalid or repeated pilot assignment")
        seen.add(pair)
    return {c: sum(r["condition"] == c for r in rows) for c in CONDITIONS}


def blank(out):
    out.mkdir(parents=True, exist_ok=True)
    schema = json.loads(
        (Path(__file__).parents[1] / "e5/narrative/experiment_config.json").read_bytes()
    )["annotation_schema"]
    for name, fields in [
        ("review", FIELDS),
        *((k, schema.keys()) for k in ("A", "B", "C")),
    ]:
        with (out / (name + ".csv")).open("x", newline="") as f:
            csv.writer(f).writerow(fields)


if __name__ == "__main__":
    import sys

    blank(Path(sys.argv[1]))
