"""Package a label-blind, reproducible FY2024 annual reference."""

import gzip
import hashlib
import json
from pathlib import Path

from finrisk.e4_core import sic_stratum
from finrisk.industry import ARTIFACT, FEATURES, SOURCE_HASH


def build():
    source = (
        Path(__file__).resolve().parents[1]
        / "research/e4_statistical_audit/replication/features.json.gz"
    )
    payload = source.read_bytes()
    if hashlib.sha256(payload).hexdigest() != SOURCE_HASH:
        raise ValueError("Unrecognized E4 source")
    groups = {}
    seen = set()
    for row in json.loads(gzip.decompress(payload)):
        cik = int(row["cik"])
        if cik in seen or row["filing_date"] > "2025-06-30":
            raise ValueError("Invalid reference cohort")
        seen.add(cik)
        sector = sic_stratum(int(row["sic"]))
        if sector != row["sector"] or sector == "Other_Nonfinancial":
            continue
        # Preserve issuer identity for leave-one-issuer-out comparisons.
        values = [
            row["metrics"][k] if (row["current"].get(d) or 0) > 0 else None
            for k, d in FEATURES.items()
        ]
        groups.setdefault(sector, []).append([cik, *values])
    return (
        json.dumps(
            {k: sorted(v) for k, v in groups.items()},
            sort_keys=True,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()


def main():
    data = build()
    ARTIFACT.write_bytes(data)
    print(hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
