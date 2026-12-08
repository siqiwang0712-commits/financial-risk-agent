"""Fail closed on missing release evidence. This does not promote any deployment."""

import csv
import json
from pathlib import Path

from scripts.verify_online import verify

ORIGINAL = (
    "apple",
    "microsoft",
    "alphabet",
    "amazon",
    "nvidia",
    "walmart",
    "home-depot",
    "ford",
    "exxon",
    "jpmorgan",
)


def assess():
    with Path("benchmarks/paired.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    if len({row["cik"] for row in rows}) != 109 or len(rows) != 109:
        raise ValueError("Invalid panel")
    folder = Path("frontend/public/examples")
    stable = 0
    for slug in (*ORIGINAL, "american-airlines", "metlife", "spirit"):
        record = json.loads((folder / f"{slug}.json").read_bytes())
        verify(record, json.loads((folder / f"{slug}.certificate.json").read_bytes()))
        if slug in ORIGINAL and record["risk_assessment"]["stable"]:
            stable += 1
        if (
            not record["recommendations"]
            or not record["industry_analysis"]["research"]["stop"]
        ):
            raise ValueError(f"Missing research evidence for {slug}")
    rated = sum(row["rating"] != "UNDETERMINED" for row in rows)
    matched = sum(int(row["matched"]) for row in rows)
    total = sum(int(row["facts"]) for row in rows)
    gates = {
        "rated_issuers": rated / 109,
        "inline_agreement": matched / total,
        "original_sample_stability": stable / 10,
    }
    return gates


def main():
    gates = assess()
    print(json.dumps(gates, indent=2))
    if (
        gates["rated_issuers"] < 0.95
        or gates["inline_agreement"] < 0.99
        or gates["original_sample_stability"] < 0.8
    ):
        raise SystemExit(
            "RELEASE BLOCKED. Financial targets incomplete. See V060_FINAL_PRODUCT_AUDIT.md."
        )
    print(
        "Quantitative checks passed. Review outstanding operational and independent gates before promotion."
    )


if __name__ == "__main__":
    main()
