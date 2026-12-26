"""Paired, frozen decision checks for a targeted set of real SEC filings."""

import argparse
import csv
import gzip
import io
import json
from collections import Counter
from pathlib import Path

from finrisk.agent import FinancialRiskAgent
from finrisk.domain import Evidence
from finrisk.enterprise.decision_bundle import DecisionBundle, verify_decision_bundle
from finrisk.online import Review
from finrisk.screening import BALANCE_PROOF, evaluate_checks

from .extract import ROOT, digest, records
from .review import ARCHIVES

PIN = "82df5389697fda0e0db8a655ef4b27011d7003f81c2910b2ef1a14ea7c0ec103"


def candidates(archive):
    if digest(archive) != ARCHIVES["2026q1.zip"]:
        raise ValueError("Unexpected SEC archive")
    for row in records(archive):
        if "facts" not in row or not 2000 <= row["sic"] < 4000:
            continue
        v = row["facts"]
        if (
            not {
                "current_liabilities",
                "shareholder_equity",
                "total_assets",
                "total_liabilities",
            }
            <= v.keys()
        ):
            continue
        if (
            v["total_liabilities"] >= 0.5 * v["total_assets"]
            or {"long_term_debt", "total_debt"} & v.keys()
            or v["total_assets"] != v["total_liabilities"] + v["shareholder_equity"]
        ):
            continue
        if all(
            q["status"] == ("open" if q["metric"] == "debt_to_assets" else "clear")
            for q in evaluate_checks(v)
        ):
            yield row["ticker"], row["accession"]


def inputs():
    path = ROOT / "screen_inputs.json.gz"
    if digest(path) != PIN:
        raise ValueError("Unexpected filing snapshot")
    return json.loads(gzip.decompress(path.read_bytes()))


def run(row, enabled):
    annual = dict(row["annual"])
    if enabled:
        annual["balance_proof"] = BALANCE_PROOF
    refs = {k: [Evidence(**e) for e in group] for k, group in row["source_map"].items()}
    agent = FinancialRiskAgent(provider=Review(None, lambda _: None))
    result = agent.run(
        row["company"],
        row["year"],
        row["current"],
        row["previous"],
        {},
        row["document"],
        row["entity_type"],
        refs,
        annual_context=annual,
    )
    if not result.decision_bundle or not verify_decision_bundle(
        DecisionBundle(**result.decision_bundle), agent.pipeline.assurance.policy
    ):
        raise ValueError("Invalid certificate")
    return result


def compare(row):
    before, after = (run(row, v) for v in (False, True))
    a = after.assessment
    ctx = row["annual"]
    checks = a["annual_screen"]["checks"]
    debt = next(q for q in checks if q["metric"] == "debt_to_assets")
    if before.assessment["triggered_rules"] != a["triggered_rules"]:
        raise ValueError("Signal changed")
    loss = ""
    if before.decision != "PASS" and after.decision == "PASS":
        required = set(debt.get("bound_inputs", ()))
        lost = {
            k
            for t in a["final_sensitivity"]["trials"]
            if t["periods"] == [ctx["period"]] and t["final_decision_impact"] is True
            for k in t["inputs"]
        }
        if (
            "total_liabilities" not in required
            or required - lost
            or ctx["conflicting_facts"]
            or not a["annual_screen"]["admitted"]
            or any(q["status"] == "open" for q in checks)
            or a["metrics"]["debt_to_assets"]["value"] is not None
        ):
            raise ValueError(f"Unsupported clearance {ctx['accession']}")
        loss = "|".join(sorted(required))
    return {
        "cik": ctx["cik"],
        "accession": ctx["accession"],
        "before": before.decision,
        "after": after.decision,
        "basis": debt["basis"],
        "upper": debt["value"] if debt["basis"] == "upper" else "",
        "individually_necessary": loss,
        "url": row["document"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    cases = inputs()
    if args.archive and list(candidates(args.archive)) != [
        (r["annual"]["cik"], r["annual"]["accession"]) for r in cases
    ]:
        raise SystemExit("Cohort mismatch")
    rows = [compare(r) for r in cases]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path = ROOT / "ceiling.csv"
    if args.write:
        path.write_text(buf.getvalue())
    elif path.read_text() != buf.getvalue():
        raise SystemExit("Decision drift")
    print(Counter((r["before"], r["after"]) for r in rows))


if __name__ == "__main__":
    main()
