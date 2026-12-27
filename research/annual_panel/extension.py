"""Verify pinned field-study observations and paired annual decisions offline."""

import argparse
import copy
import csv
import gzip
import io
import json
import re
from collections import Counter
from pathlib import Path

from finrisk.cash_evidence import FIELD
from finrisk.recovery_validation import assignment, digest
from finrisk.screening import COMPONENT_PROOF

from . import ceiling
from .extract import ROOT
from .extract import digest as sha256

PINS = {
    "extension_cases.csv": "b3ce8d7c34ce21a1c188df80cf018babe55412d3ff6dde432e88c665ec3cbadd",
    "extension.csv": "61707daded7c02a0eec70855d2ca1cc43f44fe2416d87094d145e7405d6419f6",
    "extension_inputs.json.gz": "846c33342c676bf8ffe3b7cd5d19da8c9140669ed852f519110fa28d078d6f9e",
    "component_inputs.json.gz": "320ebf9b36b7990625845e19a00ad8898fb6aa9a82ccfbbb586719994ccf0b6b",
}


def read(name):
    path = ROOT / name
    if sha256(path) != PINS[name]:
        raise ValueError(f"Unrecognized cohort file {name}")
    if name.endswith(".gz"):
        return json.loads(gzip.decompress(path.read_bytes()))
    with path.open() as f:
        return list(csv.DictReader(f))


def observations():
    rows = read("extension.csv")
    cases = read("extension_cases.csv")
    if len(rows) != 203 or len({r["cik"] for r in cases}) != 203:
        raise ValueError("Incomplete cohort")
    for row, case in zip(rows, cases, strict=True):
        if any(row[k] != v for k, v in case.items()):
            raise ValueError("Changed filing selection")
        if row["decision"]:
            if not re.fullmatch("[0-9a-f]{64}", row["certificate"]):
                raise ValueError("Missing certificate")
        elif row["status"] not in ("NO_FILING", "WRONG_ACCESSION"):
            raise ValueError("Unaccounted attempt")
        if row["arm"] and (
            assignment(digest(row["cik"])) != row["arm"]
            or int(row["verified"]) != (row["status"] == "VERIFIED")
            or not 0 <= int(row["gain"]) <= int(row["verified"])
        ):
            raise ValueError("Changed arm or observation")
    return rows


def without_spending(inputs):
    base = copy.deepcopy(inputs)
    del base["current"][FIELD]
    del base["annual"]["acquisition"]
    group = base["source_map"].pop(FIELD)
    if remaining := [e for e in group if e["period"] != base["annual"]["period"]]:
        base["source_map"][FIELD] = remaining
    return base


def elevated(result):
    return {
        (s["rule_id"], s["severity"])
        for s in result.assessment["triggered_rules"]
        if s["severity"] in ("high", "critical")
    }


def compare(group, base, enhanced):
    prior, result = (ceiling.run(x, False) for x in (base, enhanced))
    ctx = enhanced["annual"]
    a = result.assessment
    if elevated(prior) - elevated(result):
        raise ValueError("Lost elevated alert")
    necessary = ""
    if prior.decision != "PASS" and result.decision == "PASS":
        required = {FIELD}
        if group == "component":
            q = next(q for q in a["annual_screen"]["checks"] if q["rule"] == "SOL_002")
            required = set(q["bound_inputs"])
            if (
                not {"long_term_debt", "total_liabilities"} <= required
                or a["metrics"]["debt_to_assets"]["value"] is not None
            ):
                raise ValueError("Invalid component proof")
        lost = {
            k
            for t in a["final_sensitivity"]["trials"]
            if t["periods"] == [ctx["period"]]
            and t["final_decision_impact"] is True
            and t.get("final_decision") in ("REVIEW", "ABSTAIN")
            for k in t["inputs"]
        }
        if (
            required - lost
            or ctx["conflicting_facts"]
            or a.get("contradictions")
            or not a["annual_screen"]["admitted"]
        ):
            raise ValueError("Unsubstantiated clearance")
        necessary = "|".join(sorted(required))
    return [
        group,
        ctx["cik"],
        ctx["accession"],
        prior.decision,
        result.decision,
        necessary,
    ]


def pairs():
    rows = {r["accession"]: r for r in observations() if r["verified"] == "1"}
    for item in read("extension_inputs.json.gz"):
        ctx = item["annual"]
        observed = rows.pop(ctx["accession"])
        if (
            observed["cik"] != ctx["cik"]
            or ctx["acquisition"][0]["status"] != "VERIFIED"
        ):
            raise ValueError("Wrong filing or observation")
        pair = compare("extension", without_spending(item), item)
        if pair[4] != observed["decision"]:
            raise ValueError("Decision replay drift")
        yield pair
    if rows:
        raise ValueError("Omitted verification")
    for item in read("component_inputs.json.gz"):
        proposed = copy.deepcopy(item)
        proposed["annual"]["balance_proof"] = COMPONENT_PROOF
        yield compare("component", item, proposed)


def check_downloads(folder):
    from scripts.verify_online import verify

    for r in observations():
        if r["decision"]:
            record = json.loads((folder / (r["accession"] + ".json")).read_bytes())
            if (
                record["filing"]["cik"] != r["cik"]
                or record["filing"]["accession"] != r["accession"]
                or record["assessment"]["final_decision"] != r["decision"]
                or verify(record, record["certificate"]) != r["certificate"]
            ):
                raise ValueError("Mismatched trial download")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--reports", type=Path)
    args = parser.parse_args()
    if args.reports:
        check_downloads(args.reports)
    results = list(pairs())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["group", "cik", "accession", "before", "after", "necessary"])
    w.writerows(results)
    path = ROOT / "extension_pairs.csv"
    if args.write:
        path.write_text(buf.getvalue())
    elif path.read_text() != buf.getvalue():
        raise SystemExit("Paired replay drift")
    print(Counter((r[0], r[3], r[4]) for r in results))


if __name__ == "__main__":
    main()
