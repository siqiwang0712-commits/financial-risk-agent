"""Read only the public sample with a pinned archive digest. No network."""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

ARCHIVE = "5717558c2949812ed5a42fe27c2945b2c3f5642142ff6da418a8106264ee39f8"
# SEC condensed consolidated statements of operations, three-month columns.
REFERENCE = {
    "revenue": (109417, 94036),
    "gross_profit": (54770, 43718),
    "operating_income": (35695, 28202),
    "net_income": (29789, 23434),
    "eps_basic": (2.03, 1.57),
    "eps_diluted": (2.02, 1.57),
}


def check(path):
    if (
        path.stat().st_size > 5000000
        or hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE
    ):
        raise ValueError("unknown sample")
    with zipfile.ZipFile(path) as z:
        data = json.loads(z.read("AAPL_nodavyr_phase1.json"))
    filing = data["filing_comparison"]["current_filing"]
    if (
        data["company"]["cik"] != "0000320193"
        or filing["accession_number"] != "0000320193-26-000020"
    ):
        raise ValueError("filing mismatch")
    report = {}
    for key, values in REFERENCE.items():
        r = data["financials"][key]
        eps = key.startswith("eps")
        scale = 1 if eps else 1000000
        b = r["comparison_basis"]
        report[key] = {
            "matches": (r["current_value"], r["prior_year_value"])
            == tuple(v * scale for v in values)
            and r["unit"] == ("USD/shares" if eps else "USD")
            and b["current_end"] == "2026-06-27"
            and b["prior_year_end"] == "2025-06-28",
            "absent": sorted(
                {"concept", "accession", "restated", "context_id"} - r.keys()
            ),
        }
    return {"status": "RESEARCH_ONLY", "archive": ARCHIVE, "financials": report}


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
