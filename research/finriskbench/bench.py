"""Offline benchmark, standard library only. Never import the evaluated agent."""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "empirical_v1"
CORPUS = ROOT / "corpus_manifest.json"
REFERENCE = ROOT / "extraction_reference.csv"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    sources = {s["observation_id"]: s for s in json.loads(CORPUS.read_bytes())}
    tasks, answers, baseline = [], {}, []
    with REFERENCE.open(newline="") as f:
        for r in csv.DictReader(f):
            s = sources[r["observation_id"]]
            if r["accession"] != s["accession"]:
                raise ValueError("accession mismatch")
            if r["reference_status"] != "RECONCILED_UNAMBIGUOUS":
                continue
            key = r["observation_id"] + "/" + r["field"]
            gold = json.loads(r["evidence_locator"])["pre"]
            if (
                key in answers
                or not r["gold_unit"]
                or not math.isfinite(float(r["gold_value"]))
            ):
                raise ValueError("ambiguous reference")
            split = (
                "company_probe"
                if int(hashlib.sha256(s["cik"].encode()).hexdigest(), 16) % 5 == 0
                else "development"
            )
            tasks.append(
                {
                    "id": key,
                    "cik": s["cik"],
                    "year": s["fiscal_year"],
                    "sector": s["sector"],
                    "field": r["field"],
                    "statement": gold["stmt"],
                    "presentation_label": gold["plabel"],
                    "presentation_line": gold["line"],
                    "report": gold["report"],
                    "url": s["source_url"],
                    "accession": s["accession"],
                    "company_split": split,
                    "time_split": "late" if s["fiscal_year"] >= 2023 else "early",
                }
            )
            answers[key] = {
                "value": r["gold_value"],
                "unit": r["gold_unit"],
                "accession": r["accession"],
                "concept": gold["tag"],
            }
            fact = s["fact_provenance"].get(r["field"])
            val = s["facts"].get(r["field"])
            prediction = (
                None
                if not fact or val is None
                else {
                    "value": str(val),
                    "unit": fact["unit"],
                    "accession": s["accession"],
                    "concept": fact["concept"],
                }
            )
            baseline.append({"id": key, "answer": prediction})
    return tasks, answers, baseline


def score(answers, rows):
    seen = set()
    issued = wrong = unsupported = 0
    for r in rows:
        if set(r) != {"id", "answer"} or r["id"] not in answers or r["id"] in seen:
            raise ValueError("invalid or duplicate prediction")
        seen.add(r["id"])
        a = r["answer"]
        if a is None:
            continue
        g = answers[r["id"]]
        if (
            not isinstance(a, dict)
            or set(a) != set(g)
            or any(not isinstance(v, str) or len(v) > 150 for v in a.values())
        ):
            raise ValueError("invalid answer")
        v = Decimal(a["value"])
        if not v.is_finite():
            raise ValueError("nonfinite value")
        issued += 1
        wrong += int(v != Decimal(g["value"]) or a["unit"] != g["unit"])
        unsupported += int(any(a[k] != g[k] for k in ("concept", "accession")))
    if seen != set(answers) or not seen:
        raise ValueError("missing predictions")
    return {
        "tasks": len(seen),
        "issued": issued,
        "coverage": issued / len(seen),
        "value_unit_error": wrong / issued if issued else None,
        "locator_error": unsupported / issued if issued else None,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["tasks", "baseline", "score", "manifest"])
    parser.add_argument("file", nargs="?")
    args = parser.parse_args()
    tasks, answers, baseline = build()
    if args.action == "score":
        print(json.dumps(score(answers, json.loads(Path(args.file).read_bytes()))))
    elif args.action == "manifest":
        print(
            json.dumps(
                {
                    "sources": {p.name: sha(p) for p in (CORPUS, REFERENCE)},
                    "firms": len({t["cik"] for t in tasks}),
                    "filings": len({t["accession"] for t in tasks}),
                    "years": Counter(t["year"] for t in tasks),
                    "sectors": Counter(t["sector"] for t in tasks),
                    "splits": Counter(t["company_split"] for t in tasks),
                    "baseline": score(answers, baseline),
                },
                indent=2,
            )
        )
    else:
        print(json.dumps(tasks if args.action == "tasks" else baseline))


if __name__ == "__main__":
    main()
