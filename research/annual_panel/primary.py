"""Reconstruct the audit's USD observations from original SEC Inline XBRL."""

import csv
import gzip
import hashlib
import io
import json
import zipfile
from datetime import date
from decimal import Decimal

from finrisk.e4_core import EXTENDED_ALIASES
from finrisk.inline import inline_index, reconcile

from .review import ARCHIVES, ROOT, digest

FILE = ROOT / "primary.json.gz"
PIN = "621de3b4a8d1b079f0b922c66398977cc1e9e52ccd12314455241432be14ec81"
OCF = "NetCashProvidedByUsedInOperatingActivities"
CAPEX = EXTENDED_ALIASES["capital_expenditure"]
SALES = (
    *EXTENDED_ALIASES["revenue"],
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
BORROWINGS = (
    "ShortTermBorrowings",
    "DebtCurrent",
    "LongTermDebtNoncurrent",
    "LongTermDebt",
    "LongTermDebtCurrent",
    "ConvertibleDebtCurrent",
    "ConvertibleDebtNoncurrent",
    "NotesPayableCurrent",
    "NotesPayableNoncurrent",
    "LongTermDebtAndFinanceLeaseObligations",
)
EQUITY = (
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "StockholdersEquity",
)
INSTANT = (
    "Assets",
    "Liabilities",
    "LiabilitiesCurrent",
    "AccountsPayableCurrent",
    *EQUITY,
    *BORROWINGS,
)
FLOW = (OCF, *CAPEX, *SALES, "NetIncomeLoss", "ProfitLoss")


def read():
    if digest(FILE) != PIN:
        raise ValueError("Unexpected primary source revision")
    return json.loads(gzip.decompress(FILE.read_bytes()))


def extract(raw, cik, period):
    rows = []
    for (key, unit, start, end), matches in inline_index(raw, cik).items():
        if not key or not key.startswith("us-gaap:") or unit != "USD" or end != period:
            continue
        tag = key.removeprefix("us-gaap:")
        if tag in (FLOW if start else INSTANT):
            for v, ref, dec in matches:
                rows.append([tag, start, str(v), ref, dec])
    return rows


def rebuild(archives, html, log):
    """Use the original HTTP observations for cost. Do not retime local file reads."""
    result = {}
    for name, expected in ARCHIVES.items():
        path = archives / name
        if digest(path) != expected:
            raise ValueError(f"Unexpected archive {name}")
        with zipfile.ZipFile(path) as z, z.open("sub.txt") as sub:
            for row in csv.DictReader(
                io.TextIOWrapper(sub, encoding="latin1"),
                delimiter="\t",
                quoting=csv.QUOTE_NONE,
            ):
                acc = row["adsh"]
                if acc not in log:
                    continue
                cik = row["cik"]
                period = date.fromisoformat(row["period"]).isoformat()
                raw = (html / (acc + ".htm")).read_bytes()
                sha = hashlib.sha256(raw).hexdigest()
                url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{row['instance'][:-8]}.htm"
                if (
                    acc in result
                    or sha != log[acc]["sha256"]
                    or url != log[acc]["url"]
                    or len(raw) != log[acc]["bytes"]
                ):
                    raise ValueError(f"Filing mismatch {acc}")
                result[acc] = {
                    "cik": cik.zfill(10),
                    "period": period,
                    "form": row["form"],
                    "filed": date.fromisoformat(row["filed"]).isoformat(),
                    "url": url,
                    "sha256": sha,
                    "bytes": len(raw),
                    "ms": log[acc]["ms"],
                    "facts": extract(raw, cik.zfill(10), period),
                }
    if result.keys() != log.keys():
        raise ValueError("Incomplete filing archive")
    return result


def amount(doc, tag, span=None):
    """One consolidated duration only. Reconcile duplicates by disclosed precision."""
    groups = {}
    for key, start, value, ref, dec in doc["facts"]:
        if key != tag or bool(span) != bool(start):
            continue
        if start:
            days = (date.fromisoformat(doc["period"]) - date.fromisoformat(start)).days
            if not span[0] <= days <= span[1]:
                continue
        groups.setdefault(start, []).append((Decimal(value), ref, dec))
    if len(groups) != 1:
        return None
    matches = next(iter(groups.values()))
    found = reconcile(matches, {v[0] for v in matches})
    return found[0] if found else None


def notes(docs, html=None):
    """Separate narrative leads, never used to train or fill numeric inputs."""
    from finrisk.acquire import FilingText

    reasons = {}
    with (ROOT / "notes.csv").open() as file:
        for row in csv.DictReader(file):
            acc, cik = row["accession"], row["cik"]
            doc = docs[acc]
            if doc["cik"] != cik or doc["form"] != "10-K":
                raise ValueError("Narrative filing mismatch")
            if html:
                raw = (html / (acc + ".htm")).read_bytes()
                if hashlib.sha256(raw).hexdigest() != doc["sha256"]:
                    raise ValueError("Narrative document mismatch")
                parser = FilingText()
                parser.feed(raw.decode("utf-8", "replace"))
                if row["excerpt"] not in " ".join(" ".join(parser.parts).split()):
                    raise ValueError(f"Missing narrative anchor {acc}")
            reasons[acc] = row["reason"]
    return reasons
