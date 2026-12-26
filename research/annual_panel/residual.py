"""Post-hoc reconciliation of the remaining 31 issuers. No production label writes."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from finrisk.inline import inline_index

from . import followup, primary
from .review import DEBT, FCF, ROOT, resolve
from .selection import join, load

FILE = ROOT / "statement_lines.json.gz"
PIN = "2d82d16f014d37af71a7086736f2dc6550c4cdc40fa7144603d3fb4a4432d247"
# Explicitly reviewed disjoint line items on the face of each closing balance sheet.
# Accrued expenses and generic other liabilities remain inside the debt ceiling.
EXCLUSIONS = {
    "0001493152-26-013669": (1, 4),
    "0001493152-26-013664": (1, 5, 8, 10),
    "0001628280-26-021504": (1, 2, 6),
    "0001193125-26-115123": (1, 3, 5),
    "0001628280-26-013313": (1, 3, 4, 6, 7),
    "0001819848-26-000160": (1, 2, 5, 6, 7),
    "0001193125-26-107281": (1, 3, 5),
}
EMBEDDED = "0001641172-25-010529"


def rows():
    with (ROOT / "followup.csv").open() as file:
        selected = [r for r in csv.DictReader(file) if r["conditional"] == "UNKNOWN"]
    if len(selected) != 31:
        raise ValueError("Unexpected follow-up cohort")
    return selected


def statement(doc, raw):
    if hashlib.sha256(raw).hexdigest() != doc["sha256"]:
        raise ValueError("Primary source mismatch")
    index = inline_index(raw, doc["cik"])
    values = {
        (tag, ref): format(v, "f")
        for (tag, unit, start, end), group in index.items()
        if unit == "USD" and not start and end == doc["period"]
        for v, ref, _ in group
    }
    for table in ET.fromstring(raw).iterfind(".//{*}table"):
        face = []
        for tr in table.iterfind(".//{*}tr"):
            for cell in tr.iterfind(".//{*}nonFraction"):
                key = cell.get("name"), cell.get("contextRef")
                if key not in values:
                    continue
                label = " ".join(
                    "".join(next(tr.iterfind(".//{*}td"), tr).itertext())
                    .replace("\u200b", "")
                    .split()
                )
                face.append([key[0], values[key], key[1], label[:120]])
                break
        tags = [line[0] for line in face]
        if "us-gaap:Assets" in tags and "us-gaap:Liabilities" in tags:
            return face[
                tags.index("us-gaap:Assets") : tags.index("us-gaap:Liabilities") + 1
            ]
    return []


def cash_lines(doc, raw):
    if hashlib.sha256(raw).hexdigest() != doc["sha256"]:
        raise ValueError("Cash source mismatch")
    for table in ET.fromstring(raw).iterfind(".//{*}table"):
        lines = [
            " ".join("".join(tr.itertext()).replace("\u200b", "").split())
            for tr in table.iterfind(".//{*}tr")
        ]
        for i, line in enumerate(lines):
            if (
                line.lower().startswith("net cash")
                and "operating activities" in line.lower()
            ):
                return lines[i : i + 6]
    return []


def rebuild(folder, docs):
    data = {}
    for row in rows():
        for acc in row["annual"].split("|"):
            doc = docs[acc]
            data[acc] = statement(doc, (folder / (acc + ".htm")).read_bytes())
        if FCF in row["remaining"]:
            for acc in row["cash"].split("|"):
                data[acc] = cash_lines(
                    docs[acc], (folder / (acc + ".htm")).read_bytes()
                )
    return data


def bound(acc, face, doc):
    if acc not in EXCLUSIONS or not followup.balance(doc):
        return None
    assets = primary.amount(doc, "Assets")
    total = primary.amount(doc, "Liabilities")
    if (
        not face
        or Decimal(face[0][1]) != assets
        or Decimal(face[-1][1]) != total
        or len({r[0] for r in face}) != len(face)
    ):
        return None
    parts = [
        Decimal(v)
        for k, v, _, _ in face[1:-1]
        if k not in ("us-gaap:LiabilitiesCurrent", "us-gaap:LiabilitiesNoncurrent")
    ]
    # DBV reports in thousands. Allow one reporting unit for rounding in the
    # subtotal and cushion every deduction and both endpoints by a full unit.
    unit = Decimal(1000) if acc != "0001193125-26-107281" else Decimal(1)
    if any(v < 0 for v in parts) or abs(sum(parts) - total) > unit or assets <= unit:
        return None
    indices = EXCLUSIONS[acc]
    deduct = sum(Decimal(face[i][1]) for i in indices)
    if not 0 <= deduct <= total:
        return None
    residual = total - deduct + unit * (len(indices) + 1)
    if residual / assets < followup.balance(doc)[0]:
        return None
    return residual / (assets - unit)


def output(docs, data):
    previous = {
        r["cik"]: r
        for r in json.loads((ROOT / "review.json").read_text())["rows"]
        if r["evidence"]
    }
    locked = {r["cik"]: r for r in join(load("predictions"), load("labels"))}
    result = []
    for row in rows():
        cik = row["cik"]
        raw = locked[cik]
        detail, _, _ = followup.assess(raw, docs, previous[cik])
        conditions = dict(v.split("=") for v in raw["conditions"].split("|"))
        if detail["new_from_locked"]:
            conditions.update(
                v.split("=") for v in detail["new_from_locked"].split("|")
            )
        if resolve(conditions) != "UNKNOWN":
            raise ValueError("Already resolved")
        acc = raw["annual_source"]
        if docs[acc]["cik"] != cik:
            raise ValueError("Wrong issuer")
        face = data[acc]
        upper = bound(acc, face, docs[acc])
        change = ""
        exclusions = []
        lead = row["follow_up"]
        if (
            upper is not None
            and upper < Decimal("0.0999999999")
            and conditions[DEBT] == "UNKNOWN"
        ):
            conditions[DEBT] = "FALSE"
            exclusions = [face[i][0] for i in EXCLUSIONS[acc]]
            change = "DEBT_INCREASE_EXCLUDED"
        if (
            EMBEDDED in row["cash"].split("|")
            and conditions[FCF] == "UNKNOWN"
            # In this exact table there are two uses and no investing receipts.
            # Even assigning the entire USD 57k outflow to capex leaves positive OCF.
            and data[EMBEDDED][:5]
            == [
                "Net cash, cash equivalents and restricted cash provided by operating activities 560 123",
                "Cash flows from investing activities:",
                "Payments related to asset acquisition (57) -",
                "Purchases of property and equipment - (14)",
                "Net cash, cash equivalents and restricted cash used in investing activities (57) (14)",
            ]
            and primary.amount(docs[EMBEDDED], primary.OCF, (80, 100)) == 560000
        ):
            conditions[FCF] = "FALSE"
            change = "INVESTING_OUTFLOW_CEILING"
        remaining = [k for k, v in conditions.items() if v == "UNKNOWN"]
        if change:
            lead = (
                "CONFIRM_ASSUMPTIONS"
                if resolve(conditions) != "UNKNOWN"
                else (
                    "UNDEFINED_GROWTH" if row["note"] == "ZERO_BASE" else "MATCH_SALES"
                )
            )
        elif FCF in remaining:
            lead = (
                "CHECK_DASH_SCOPE"
                if cik == "0000061004"
                else "CHECK_INVESTING_BREAKDOWN"
            )
        result.append(
            {
                "cik": cik,
                "conditional": resolve(conditions),
                "finding": change,
                "follow_up": lead,
                "remaining": "|".join(sorted(remaining)),
                "debt_cap_pct": f"{upper * 100:.4f}" if upper is not None else "",
                "deductions": "|".join(exclusions),
                "balance_rows": len(face),
                "annual": row["annual"],
                "cash": row["cash"] if FCF in row["remaining"] else "",
                "source": docs[acc]["url"],
            }
        )
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(result[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(result)
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    docs = primary.read()
    if primary.digest(FILE) != PIN:
        raise ValueError("Statement line drift")
    data = json.loads(gzip.decompress(FILE.read_bytes()))
    if args.html and rebuild(args.html, docs) != data:
        raise ValueError("Raw statement drift")
    content = output(docs, data)
    path = ROOT / "residual.csv"
    if args.write:
        path.write_text(content)
    elif content != path.read_text():
        raise SystemExit("Residual cohort drift")


if __name__ == "__main__":
    main()
