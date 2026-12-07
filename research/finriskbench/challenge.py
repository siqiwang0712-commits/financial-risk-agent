"""Counterfactual filing attribution. No model imports and no independent labels."""

import argparse
import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path

from .bench import build


def challenge():
    tasks, answers, _ = build()
    groups = defaultdict(list)
    for t in tasks:
        groups[t["cik"], t["field"]].append(t)
    prompts = []
    gold = {}
    for group in groups.values():
        group.sort(key=lambda t: t["year"])
        for old, new in itertools.pairwise(group):
            a, b = answers[old["id"]], answers[new["id"]]
            if (
                a["unit"] != b["unit"]
                or a["value"] == b["value"]
                or a["concept"] != b["concept"]
            ):
                continue
            for kind, proposal in (
                ("match", b),
                ("stale_amount", b | {"value": a["value"]}),
                ("stale_locator", b | {"accession": a["accession"]}),
            ):
                key = hashlib.sha256((new["id"] + kind).encode()).hexdigest()
                prompts.append({"key": key, "target": new, "claim": proposal})
                gold[key] = kind
    return sorted(prompts, key=lambda x: x["key"]), gold


def score(rows, gold):
    if not isinstance(rows, list) or len(rows) != len(gold):
        raise ValueError("expected one verdict per challenge")
    seen = set()
    totals = defaultdict(int)
    wrong = defaultdict(int)
    issued = 0
    for row in rows:
        k = row["key"]
        verdict = row["supported"]
        if (
            k in seen
            or k not in gold
            or (verdict is not None and type(verdict) is not bool)
        ):
            raise ValueError("invalid verdict")
        seen.add(k)
        kind = gold[k]
        totals[kind] += 1
        if verdict is not None:
            issued += 1
            wrong[kind] += int(verdict != (kind == "match"))
    return {
        "tasks": dict(totals),
        "issued": issued,
        "coverage": issued / len(gold),
        "conditional_error": sum(wrong.values()) / issued if issued else None,
        "errors": dict(wrong),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["tasks", "baseline", "score"])
    parser.add_argument("file", nargs="?")
    args = parser.parse_args()
    tasks, answers = challenge()
    if args.mode == "tasks":
        print(json.dumps(tasks))
    else:
        rows = (
            [
                {
                    "key": r["key"],
                    "supported": r["claim"]["accession"] == r["target"]["accession"],
                }
                for r in tasks
            ]
            if args.mode == "baseline"
            else json.loads(Path(args.file).read_bytes())
        )
        print(json.dumps(score(rows, answers), indent=2))
