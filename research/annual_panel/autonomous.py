"""Replay the liquid-asset proof, later filing checks and optional original documents."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from finrisk.acquire import FilingText
from finrisk.instance_check import compare, instance_url, packet
from finrisk.screening import LIQUIDITY_PROOF, filing_checks

from . import ceiling, extension, targeted
from .extract import ROOT


def require(ok):
    if not ok:
        raise ValueError("Autonomous recovery study drift")


def verify(source=None, reports=None):
    for name, expected in [
        (
            "updates.json",
            "bd681918abc9be0b10ea156d11db2b5b57c04d1f80f82a44d880530704ba836f",
        ),
        (
            "instance_checks.csv",
            "886b33b2085c5fe25a45c149a60c6085efa9b0f61fc5535e4ee8cc9bee237e6c",
        ),
    ]:
        require(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected)
    updates = json.loads((ROOT / "updates.json").read_bytes())
    with (ROOT / "targeted.csv").open() as f:
        pending = {
            r["cik"]: r for r in csv.DictReader(f) if r["conditional"] == "UNKNOWN"
        }
    docs = targeted.primary.read()
    require(
        len(updates) == len(pending) == 16
        and {u["cik"] for u in updates} == set(pending)
    )
    for u in updates:
        old = docs[pending[u["cik"]]["annual"].split("|")[1]]
        require(
            u["filed"] > old["filed"] and u["accession"].replace("-", "") in u["url"]
        )
        if source:
            raw = (source / (u["accession"] + ".htm")).read_bytes()
            parser = FilingText()
            parser.feed(raw.decode("utf8"))
            text = " ".join(" ".join(parser.parts).replace("\u200b", "").split())
            require(
                hashlib.sha256(raw).hexdigest() == u["sha256"] and u["excerpt"] in text
            )
    with (ROOT / "instance_checks.csv").open() as f:
        checks = list(csv.DictReader(f))
    inputs = extension.read("extension_inputs.json.gz")
    match = {x["annual"]["accession"]: x for x in inputs}
    require(
        len(checks) == len(match) == 70
        and {x["accession"] for x in checks} == set(match)
    )
    transitions = Counter()
    for check in checks:
        a = check["accession"]
        row = match[a]
        ctx = row["annual"]
        require(check["cik"] == ctx["cik"] and check["status"] == "CORROBORATED")
        if source and reports:
            report = json.loads((reports / (a + ".json")).read_bytes())
            require(row == report["inputs"])
            p = packet(report["filing"])
            receipt = compare(p, (source / (a + ".xml")).read_bytes())
            require(
                instance_url(p) == check["url"]
                and receipt["sha256"] == check["sha256"]
                and receipt["status"] == check["status"]
                and len(receipt["matched"]) == int(check["fields"])
                and "|".join(receipt["rounded"]) == check["rounded"]
            )
        enabled = {**ctx, "liquidity_proof": LIQUIDITY_PROOF}
        rows = filing_checks(row, enabled)
        if filing_checks(row, ctx) == rows:
            continue
        before = ceiling.run(row, False)
        after = ceiling.run({**row, "annual": enabled}, False)
        require(
            before.assessment["triggered_rules"] == after.assessment["triggered_rules"]
        )
        transitions[before.decision, after.decision] += 1
        if after.decision == "PASS":
            lost = {
                k
                for t in after.assessment["final_sensitivity"]["trials"]
                if t["periods"] == [ctx["period"]]
                and t["final_decision_impact"]
                and t["final_decision"] in ("REVIEW", "ABSTAIN")
                for k in t["inputs"]
            }
            require(
                set(rows[1]["bound_inputs"]) <= lost
                and after.assessment["metrics"]["quick_ratio"]["value"] is None
            )
    require(
        transitions
        == {
            ("ABSTAIN", "ABSTAIN"): 2,
            ("REVIEW", "REVIEW"): 2,
            ("ABSTAIN", "PASS"): 1,
            ("REVIEW", "PASS"): 1,
        }
    )
    print(
        "Later filings",
        len(updates),
        "instance checks",
        len(checks),
        "paired decisions",
        dict(transitions),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--reports", type=Path)
    args = parser.parse_args()
    verify(args.source, args.reports)
