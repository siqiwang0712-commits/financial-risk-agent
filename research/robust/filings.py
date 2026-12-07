"""Second rendering of three exposed filings, transcribed from consolidated balance sheets."""

import json

from research.finriskbench.bench import CORPUS
from research.v050.core import acquire

# SEC document, actual statement date, current assets and liabilities in USD millions
CHECKS = {
    "0000320193-21-000105": (
        "0000320193",
        "aapl-20210925.htm",
        "2021-09-25",
        134836,
        125481,
    ),
    "0000037996-24-000009": (
        "0000037996",
        "f-20231231.htm",
        "2023-12-31",
        121481,
        101531,
    ),
    "0001564590-22-026876": (
        "0000789019",
        "msft-10k_20220630.htm",
        "2022-06-30",
        169684,
        95082,
    ),
}


def crosscheck(row):
    key = row["accession"]
    if key not in CHECKS:
        return None
    issuer, name, date, a, b = CHECKS[key]
    url = (
        f"https://www.sec.gov/Archives/edgar/data/{int(issuer)}/{key.replace('-', '')}/"
    )
    facts, active, _ = acquire(row)
    if row["cik"] != issuer or row["source_url"] != url:
        status = "IDENTITY_MISMATCH"
    elif "ratio" not in active or (
        facts["current_assets"],
        facts["current_liabilities"],
    ) != (a * 10**6, b * 10**6):
        status = "VALUE_OR_CONTEXT_MISMATCH"
    elif date != row["period_end"]:
        status = "DATE_MISMATCH"
    else:
        status = "TWO_TOTALS_MATCH"
    return {
        "document": url + name,
        "statement": date,
        "status": status,
        "authority": False,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            [v for r in json.loads(CORPUS.read_bytes()) if (v := crosscheck(r))],
            indent=2,
        )
    )
