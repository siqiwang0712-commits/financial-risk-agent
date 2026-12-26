"""Read original filings in SEC Financial Statement Data Sets, one archive at a time."""

import csv
import gzip
import hashlib
import io
import json
import math
import sys
import zipfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from finrisk.e4_core import EXTENDED_ALIASES, _comparative_period, _select
from finrisk.sec_bulk import (
    _accepted,
    _select_reported_duration_fact,
    add_twelve_months,
)

SEC = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/"
FLOWS = ("operating_cash_flow", "capital_expenditure")
TAGS = {tag.encode() for tags in EXTENDED_ALIASES.values() for tag in tags}
QUARTERLY = {tag.encode() for k in FLOWS for tag in EXTENDED_ALIASES[k]}
ROOT = Path(__file__).parent


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def facts(rows, period):
    values = (
        {k: _select(rows, k, period)[0] for k in EXTENDED_ALIASES} if period else {}
    )
    if (
        values
        and values["total_debt"] is None
        and None not in (values["short_term_debt"], values["long_term_debt"])
    ):
        values["total_debt"] = values["short_term_debt"] + values["long_term_debt"]
    return {k: v for k, v in values.items() if v is not None}


def records(path, *, issuers=None):
    with zipfile.ZipFile(path) as archive:
        with archive.open("sub.txt") as sub:
            filings = {
                r["adsh"].encode(): r
                for r in csv.DictReader(
                    io.TextIOWrapper(sub, encoding="latin1"),
                    delimiter="\t",
                    quoting=csv.QUOTE_NONE,
                )
                if r["form"] in ("10-Q", "10-K")
                and r["cik"].isdigit()
                and (issuers is None or r["cik"].zfill(10) in issuers)
                and r["period"].isdigit()
                and r["fy"].isdigit()
            }
        tags = {
            a: TAGS if s["form"] == "10-K" else QUARTERLY for a, s in filings.items()
        }
        grouped = defaultdict(list)
        with archive.open("num.txt") as nums:
            fields = nums.readline().decode().strip().split("\t")
            if fields[:2] != ["adsh", "tag"] or not {
                "segments",
                "coreg",
                "uom",
                "value",
                "version",
            } <= set(fields):
                raise ValueError("Unknown SEC schema")
            for line in nums:
                adsh, tag, *_ = line.split(b"\t", 2)
                if adsh not in tags or tag not in tags[adsh]:
                    continue
                row = dict(zip(fields, line.decode("latin1").split("\t"), strict=False))
                if (
                    row["uom"] != "USD"
                    or row["coreg"]
                    or row["segments"]
                    or not row["version"].startswith("us-gaap/")
                ):
                    continue
                if row["value"] and math.isfinite(float(row["value"])):
                    grouped[adsh].append(row)
    for key, s in filings.items():
        rows = grouped[key]
        period = s["period"]
        filed = date.fromisoformat(s["filed"]).isoformat()
        available = max(_accepted(s["accepted"] or s["filed"]), filed + "T23:59:59Z")
        flows = [_select_reported_duration_fact(rows, k, period) for k in FLOWS]
        ocf, capex = (v for v, _ in flows)
        item = {
            "ticker": s["cik"].zfill(10),
            "accession": s["adsh"],
            "source_available_time": available,
            "fiscal_year": int(s["fy"]),
            "free_cash_flow": None if None in (ocf, capex) else ocf - capex,
        }
        if s["form"] == "10-K":
            prev = _comparative_period(rows, period)
            item.update(
                sic=int(s["sic"] or 0),
                ein=s["ein"],
                period=period,
                filing_date=filed,
                information_cutoff=available,
                outcome_window_end=add_twelve_months(datetime.fromisoformat(available))
                .isoformat()
                .replace("+00:00", "Z"),
                observation_id=s["adsh"],
                facts=facts(rows, period),
                previous=facts(rows, prev),
            )
        if issuers is not None:
            item["archive"] = path.name
            item["period"] = period
            item["flows"] = [
                [amount, proof["concept"], proof["qtrs"]] if proof else None
                for amount, proof in flows
            ]
            # Never infer a sign from disagreeing observations of the same concept.
            item["ambiguous_flow"] = any(
                proof
                and any(
                    r["tag"] == proof["concept"]
                    and r["qtrs"] == proof["qtrs"]
                    and r["ddate"] == period
                    and float(r["value"]) != amount
                    for r in rows
                )
                for amount, proof in flows
            )
        yield item


def extract(path):
    sha = digest(path)
    manifest = ROOT / "sources.json"
    if manifest.exists() and json.loads(manifest.read_bytes())[path.name] != sha:
        raise ValueError("Unrecognized archive revision: " + path.name)
    output = path.with_suffix(".json.gz")
    with gzip.open(output.with_suffix(".partial"), "wt", encoding="utf8") as f:
        for row in records(path):
            f.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")
    output.with_suffix(".partial").replace(output)
    print(path.name, sha, flush=True)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        extract(Path(name))
