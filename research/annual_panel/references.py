"""Build descriptive peer data and a high-precision SEC to FR Y-9C crosswalk."""

import csv
import gzip
import io
import json
import math
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from finrisk.e4_core import sic_stratum
from finrisk.industry import FEATURES
from finrisk.metrics import calculate_metrics

from .extract import ROOT, digest
from .study import read_panel

CODES = ("BHCAP793", "BHCA7206", "BHCA7205", "BHCA7204")


def sectors(panel):
    groups = defaultdict(list)
    for cik, rows in sorted(panel.items()):
        latest = next(
            (
                r
                for r in reversed(rows)
                if "facts" in r and "2022-07-01" <= r["filing_date"] <= "2025-06-30"
            ),
            None,
        )
        if not latest:
            continue
        sector = sic_stratum(latest["sic"])
        if sector == "Other_Nonfinancial":
            continue
        v = latest["facts"]
        m = calculate_metrics(v, latest["fiscal_year"])
        values = [
            m[k].value if (v.get(d) or 0) > 0 else None for k, d in FEATURES.items()
        ]
        if any(x is not None for x in values):
            groups[sector].append([int(cik), *values])
    return groups


def banks(folder, panel):
    """Do not substitute deposit-taking subsidiary returns for consolidated parents."""
    table = {}
    for name, sha in json.loads((ROOT / "sources.json").read_bytes()).items():
        if not name.startswith("BHCF"):
            continue
        if digest(folder / name) != sha:
            raise ValueError(name)
        period = name[4:12]
        with (
            zipfile.ZipFile(folder / name) as z,
            z.open(name.replace(".ZIP", ".txt")) as f,
        ):
            source = csv.DictReader(
                io.TextIOWrapper(f, encoding="latin1"), delimiter="^"
            )
            data = [
                r
                for r in source
                if r["RSSD9999"] == period
                and r["BHCK2170"]
                and all(r[k] for k in CODES)
            ]
        counts = Counter(r["RSSD6191"].zfill(9) for r in data)
        mapping = {}
        for r in data:
            ein = r["RSSD6191"].zfill(9)
            values = [float(r[k]) for k in CODES]
            if (
                ein.isdigit()
                and int(ein)
                and counts[ein] == 1
                and all(math.isfinite(v) for v in values)
            ):
                mapping[ein] = [int(r["RSSD9001"]), int(r["BHCK2170"]) * 1000, *values]
        sec = [
            r
            for rows in panel.values()
            for r in rows
            if r.get("period") == period and 6000 <= r["sic"] < 7000
        ]
        matched = {}
        unique = Counter(r["ein"].zfill(9) for r in sec)
        for r in sec:
            ein = r["ein"].zfill(9)
            assets = r["facts"].get("total_assets")
            if unique[ein] != 1 or ein not in mapping or not assets:
                continue
            rssd, amount, *_ = mapping[ein]
            if abs(assets - amount) <= 500000:
                matched[r["ticker"]] = [rssd, r["accession"]]
        table[period] = {
            "sha256": sha,
            "codes": CODES,
            "issuers": matched,
            "rows": sorted(mapping.values()),
        }
    return table


def main(folder):
    panel = read_panel(folder)
    for name, obj in [("peers", sectors(panel)), ("regulatory", banks(folder, panel))]:
        path = folder / (name + ".json.gz")
        path.write_bytes(
            gzip.compress(
                json.dumps(
                    obj, separators=(",", ":"), sort_keys=True, allow_nan=False
                ).encode(),
                mtime=0,
            )
        )
        print(path, digest(path), path.stat().st_size)
        for key, group in obj.items():
            if name == "peers":
                print(
                    key,
                    len(group),
                    [sum(r[i] is not None for r in group) for i in range(1, 5)],
                )
            else:
                print(
                    key,
                    len(group["rows"]),
                    len(group["issuers"]),
                    [group["issuers"].get(k) for k in ["0000019617", "0000070858"]],
                )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
