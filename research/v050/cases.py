"""Exposed filing examples. No external LLM and no invented verified citations."""

import json
from pathlib import Path

from finrisk.assurance import verify_decision_certificate
from finrisk.llm import MockNarrativeProvider
from finrisk.pipeline import FinRiskPipeline

from research.finriskbench.bench import CORPUS


def generate(output: Path):
    records = json.loads(CORPUS.read_bytes())
    pipeline = FinRiskPipeline(provider=MockNarrativeProvider())
    output.mkdir(exist_ok=True, parents=True)
    for key in ["aapl-2021", "msft-2022", "f-2023"]:
        row = next(s for s in records if s["observation_id"] == key)
        assessment = pipeline.assess(
            row["ticker"], row["fiscal_year"], row["facts"], document=row["accession"]
        )
        decision = pipeline.decide(assessment)
        cert = decision["decision_certificate"]
        if not verify_decision_certificate(cert, pipeline.assurance.policy):
            raise ValueError("invalid certificate")
        case = {
            "source": {
                k: row[k]
                for k in [
                    "source_url",
                    "source_hash",
                    "accession",
                    "cik",
                    "fiscal_year",
                    "fact_provenance",
                    "facts",
                ]
            },
            "acquisition": "offline corpus_manifest by observation_id, no passage evidence supplied",
            "metrics": decision["metrics"],
            "score": decision["overall_score"],
            "proposal": decision["proposed_decision"],
            "final": decision["final_decision"],
            "reasons": decision["assurance"]["reason_codes"],
            "certificate": cert,
        }
        (output / (key + ".json")).write_text(
            json.dumps(case, indent=1, allow_nan=False) + "\n"
        )
        print(key, case["score"], case["proposal"], case["final"], case["reasons"])


if __name__ == "__main__":
    import sys

    generate(Path(sys.argv[1]))
