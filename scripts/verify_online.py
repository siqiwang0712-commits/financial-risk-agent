"""Verify a downloaded annual analysis and its separately downloaded certificate."""

import argparse
import json
from pathlib import Path

from finrisk.agent import FinancialRiskAgent
from finrisk.annual_decision import filing_context
from finrisk.banking import bank_checks, bank_metrics
from finrisk.domain import Evidence
from finrisk.enterprise.decision import canonical_hash, material_decision_payload
from finrisk.enterprise.decision_bundle import DecisionBundle, verify_decision_bundle
from finrisk.enterprise.domain import AnalysisSnapshot
from finrisk.industry import ARTIFACT_HASH, peers
from finrisk.outlook import outlook
from finrisk.pipeline import FinRiskPipeline
from finrisk.regulatory import regulatory
from finrisk.screening import annual_checks, filing_checks
from finrisk.workspace import Excerpts


def verify(record, certificate):
    if record["certificate"] != certificate:
        raise ValueError("Certificate belongs to a different record.")
    policy = FinRiskPipeline(provider=Excerpts(None)).assurance.policy
    if not verify_decision_bundle(DecisionBundle(**certificate), policy):
        raise ValueError("Invalid certificate or incompatible policy.")
    # The agent hashes page numbers as integers. JSON object keys are strings,
    # whose sort order differs for blocks 9 and 10. Restore the original type.
    pages = record["inputs"]["pages"]
    if any(
        not key.isascii() or not key.isdigit() or str(int(key)) != key for key in pages
    ):
        raise ValueError("Invalid block locator.")
    inputs = {**record["inputs"], "pages": {int(k): v for k, v in pages.items()}}
    for value, field in ((inputs, "input_hash"), (record["assessment"], "output_hash")):
        if canonical_hash(material_decision_payload(value)) != certificate[field]:
            raise ValueError(f"Mismatch in {field}.")
    # New records include the final, post-admission trials. Rebuild them from the
    # certificate-bound inputs, including disclosure failures and omitted context.
    current = "replay" in certificate["component_versions"]
    if current:
        snapshot = AnalysisSnapshot(
            certificate["bundle_id"],
            certificate["organization_id"],
            certificate["entity_id"],
            certificate["input_hash"],
            certificate["output_hash"],
            certificate["document_hashes"],
            certificate["component_versions"],
            inputs,
            record["assessment"],
        )
        result = FinancialRiskAgent(provider=Excerpts(None)).replay(snapshot)
        if not result.get("diff", {}).get("match"):
            raise ValueError("Offline assessment replay failed: " + result["status"])
        if "checks" not in record.get("brief", {}):
            raise ValueError("Annual checks missing from report.")
    # Older downloads predate the per-question projection.
    if "checks" in record.get("brief", {}):
        filing = record["filing"]
        screen = record["assessment"].get("annual_screen")
        if inputs.get("entity_type") == "bank":
            refs = {
                k: [Evidence(**e) for e in v] for k, v in inputs["source_map"].items()
            }
            metrics = bank_metrics(
                inputs["current"],
                inputs["previous"],
                inputs["year"],
                refs,
                inputs["document"],
            )
            checks = bank_checks({k: vars(m) for k, m in metrics.items()})
            reference = {"reason": "BANK", "metrics": {}}
        else:
            checks = (
                filing_checks(inputs, filing_context(filing))
                if screen
                else annual_checks(inputs, filing["period"])
            )
            if screen:
                _, reference = peers(
                    filing_context(filing),
                    checks,
                    inputs["entity_type"],
                    legacy=screen["peers"].get("artifact") == ARTIFACT_HASH,
                )
        if screen and (
            inputs.get("annual") != filing_context(filing)
            or screen["checks"] != checks
            or screen["peers"] != reference
            or (
                not current
                and "outlook" in screen
                and screen["outlook"] != outlook(inputs, inputs["annual"])
            )
            or (
                not current
                and "regulatory" in screen
                and screen["regulatory"] != regulatory(inputs, inputs["annual"])
            )
        ):
            raise ValueError("Annual checks or peers do not match the frozen evidence.")
        if (
            filing["url"] != inputs["document"]
            or int(filing["period"][:4]) != inputs["year"]
            or record["brief"]["checks"] != checks
        ):
            raise ValueError("Annual checks do not match the frozen evidence.")
    for claim in record["disclosures"]:
        evidence = claim["evidence"]
        if (
            not evidence["verified"]
            or not evidence["source_text"]
            or evidence["source_text"] not in pages[str(evidence["page"])]
        ):
            raise ValueError("Disclosure quote does not match its block.")
    return certificate["certificate_hash"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("certificate", type=Path)
    args = parser.parse_args()
    print(
        verify(
            json.loads(args.analysis.read_bytes()),
            json.loads(args.certificate.read_bytes()),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
