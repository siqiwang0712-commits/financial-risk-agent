"""Re-run the preregistered retrieval comparison without using the production journal."""

import argparse
import copy
import csv
import gzip
import io
import json
from collections import Counter
from pathlib import Path

from finrisk.cash_evidence import FIELD, VERSION, statement_amount, statement_file
from finrisk.screening import BALANCE_PROOF

from . import ceiling
from .extract import ROOT, digest

CASES = "e556eb50a85b1e0813d9565460bac61d4f7db2437b78e78b7ba5985948111a48"
PIN = "1d9b84ba902787b42afe1da3f7e84d9911c3f14a0796105ad2bc2a2c87a5c482"


def pairs():
    path = ROOT / "pilot_inputs.json.gz"
    if digest(path) != PIN or digest(ROOT / "pilot_cases.csv") != CASES:
        raise ValueError("Unrecognized pilot revision")
    records = json.loads(gzip.decompress(path.read_bytes()))
    with (ROOT / "pilot_cases.csv").open() as file:
        ids = [(r["cik"], r["accession"]) for r in csv.DictReader(file)]
    development = ceiling.inputs()
    ids.extend((d["annual"]["cik"], d["annual"]["accession"]) for d in development)
    if len(ids) != 85 or len({a for a, _ in ids}) != 85:
        raise ValueError("Unexpected pilot population")
    for i, (item, (cik, acc)) in enumerate(zip(records, ids, strict=True)):
        before = item["baseline"] if i < 42 else development[i - 42]
        before["annual"]["balance_proof"] = BALANCE_PROOF
        if (
            (item["group"] == "pilot_cases") != (i < 42)
            or item["acc"] != acc
            or before["annual"]["accession"] != acc
            or before["annual"]["cik"] != cik
        ):
            raise ValueError("Mismatched case")
        after = copy.deepcopy(before)
        action = item["action"]
        if action:
            if (
                action["method"] != VERSION
                or action["field"] != FIELD
                or len(item["requests"]) > 2
            ):
                raise ValueError("Unexpected recovery method")
            after["annual"]["acquisition"] = [action]
            if action["status"] == "VERIFIED":
                if (
                    FIELD in before["current"]
                    or item["ref"]["value"] != action["amount"]
                ):
                    raise ValueError("Unexpected existing or conflicting fact")
                after["current"][FIELD] = action["amount"]
                after["source_map"].setdefault(FIELD, []).insert(0, item["ref"])
        yield item, before, after


def check_source(folder, item, period):
    action = item["action"]
    if not action:
        return
    stem = item["acc"].replace("-", "") + "-"
    summary = folder / (stem + "FilingSummary.xml")
    if digest(summary) != action["summary_sha256"]:
        raise ValueError("Filing summary drift")
    name = statement_file(summary.read_bytes())
    if name:
        report = folder / (stem + name)
        if digest(report) != action["statement_sha256"]:
            raise ValueError("Cash statement drift")
        result = statement_amount(report.read_bytes(), period)
        if result and result == (action.get("amount"), action.get("label")):
            return
    if action["status"] == "VERIFIED":
        raise ValueError("Uncorroborated cash-flow row")


def compare(item, before, after):
    base = ceiling.run(before, True)
    result = ceiling.run(after, True) if item["action"] else base
    a = result.assessment

    def elevated(assessment):
        return {
            (s["rule_id"], s["severity"])
            for s in assessment["triggered_rules"]
            if s["severity"] in ("high", "critical")
        }

    if elevated(base.assessment) - elevated(a):
        raise ValueError("Lost elevated alert")
    action = item["action"] or {}
    loss = ""
    if base.decision != "PASS" and result.decision == "PASS":
        lost = [
            r.get("final_decision")
            for r in a["final_sensitivity"]["trials"]
            if FIELD in r["inputs"]
            and r["periods"] == [after["annual"]["period"]]
            and r["final_decision_impact"] is True
        ]
        if (
            action.get("status") != "VERIFIED"
            or after["annual"]["conflicting_facts"]
            or a.get("contradictions")
            or len(lost) != 1
            or lost[0] not in ("REVIEW", "ABSTAIN")
            or not a["annual_screen"]["admitted"]
        ):
            raise ValueError("Unsupported clearance")
        loss = lost[0]
    return {
        "cohort": item["group"],
        "cik": before["annual"]["cik"],
        "accession": item["acc"],
        "before": base.decision,
        "after": result.decision,
        "withdrawn": loss,
        "status": action.get("status", "NOT_ELIGIBLE"),
        "fetches": len(item["requests"]),
        "ms": item["ms"],
        "statement": action.get("statement", ""),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--responses", type=Path)
    args = parser.parse_args()
    rows = []
    for item, before, after in pairs():
        if args.responses:
            check_source(args.responses, item, before["annual"]["period"])
        rows.append(compare(item, before, after))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    path = ROOT / "pilot.csv"
    if args.write:
        path.write_text(buf.getvalue())
    elif path.read_text() != buf.getvalue():
        raise SystemExit("Pilot replay drift")
    print(Counter((r["cohort"], r["before"], r["after"]) for r in rows))


if __name__ == "__main__":
    main()
