"""Audited face and note scenarios for 26 outstanding cases. No label writes."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from finrisk.acquire import FilingText

from . import followup, primary
from .review import DEBT, FCF, ROOT, resolve
from .selection import join, load

FILE = ROOT / "comparatives.json.gz"
PIN = "0b4961cef0d79102d5c5baf80e62673977a6eac1c542613851787c7f46cab73e"
# Zero-based lines in the rendered comparative balance sheets. For each issuer:
# last liability total, skipped subtotals or duplicates, funded borrowings,
# and additional ambiguous components. Both columns must reconcile separately.
PLAN = {
    924515: (18, (12, 17), (6, 7, 8, 9, 10, 14, 15, 16), ()),
    1066764: (6, (4,), (3,), (1, 2)),
    1119190: (14, (3, 9, 13), (7, 8, 10, 11), (1, 2, 6, 12)),
    1410738: (2, (), (), (1,)),
    1425627: (10, (8,), (6, 7), ()),
    1546853: (5, (4,), (), (1, 2)),
    1574094: (6, (3,), (), ()),
    1589150: (11, (5, 10), (3, 4, 8), (2, 9)),
    1590750: (8, (3,), (4,), (6, 7)),
    1626644: (7, (), (5, 6), (1, 2, 4)),
    1661059: (6, (3,), (), (5,)),
    1681682: (7, (3, 6), (), (1,)),
    1716621: (14, (8,), (3, 4, 5, 11, 12), (2, 6, 9)),
    1784058: (8, (6,), (), (4, 5)),
    1785056: (15, (9,), (5, 8, 13, 14), (2, 11)),
    1807887: (14, (3, 9, 12), (7, 8), (4, 6)),
    1825452: (12, (8,), (3, 4, 9, 10, 11), (1, 5)),
    1852016: (9, (6,), (5,), (1, 3, 4)),
    1912540: (4, (3,), (), (2,)),
}
# Inspect the note breakdown instead of excluding generic accruals.
# Each tuple is (line, all comparative components, index of residual 'Other').
ACCRUALS = {
    924515: (3, [(1073, 424), (115, 81), (291, 243), (35, 26), (195, 227), (9, 10)], 5),
    1425627: (2, [(199507, 293395), (392639, 0), (109137, 0), (165052, 204733)], 3),
    1574094: (2, [(748, 817), (300, 432), (105, 66), (10, 8)], 3),
    1590750: (
        2,
        [
            (19657, 10638),
            (15987, 19370),
            (10000, 0),
            (8595, 11585),
            (3827, 2323),
            (2442, 860),
            (753, 513),
            (385, 154),
            (367, 288),
        ],
        5,
    ),
    1661059: (
        2,
        [
            (851, 1753),
            (862, 371),
            (177, 332),
            (1005, 796),
            (5000, 0),
            (525, 845),
            (135, 124),
        ],
        6,
    ),
}
NOTES = {
    924515: "Other accrued expenses 9 10 Total $ 1,718 $ 1,011",
    1425627: "Other 165,052 204,733 Accrued expenses $ 866,335 $ 498,128",
    1574094: "Other 10 8 Total accrued expenses $ 1,163 $ 1,323",
    1590750: "Other accrued liabilities 2,442 860",
    1661059: "Other 135 124 Total accrued liabilities $ 8,555 $ 4,221",
    1807887: "362,500 Agile Capital Funding and Agile Lending 613,985 NPA Note Holders – in default 2,850,000 Debt discount ( 21,875 ) Total principal balance 3,804,610",
    1410738: "no revenues, cost of revenues or gross margin for the years ending September 30, 2025 and 2024",
    1517681: "years ended June 30, 2025 and 2024, we generated no revenue",
    1784058: "loaned working capital to Pony HK and Universe Travel with no interest",
    1912540: "which is unsecured, non-interest bearing, and due on demand",
    1130166: "Product Revenue – Fire Safety $ 747 $ — Clinical trial supply — 43 Revenues $ 747 $ 43",
    61004: "Capital expenditures — — — — — — Three Months Ended March 31, 2024",
}
THOUSANDS = {924515, 1574094, 1590750, 1661059, 1716621, 1785056}


def cohort():
    with (ROOT / "residual.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["conditional"] == "UNKNOWN"]
    if len(rows) != 26 or {
        int(r["cik"]) for r in rows if DEBT in r["remaining"]
    } != set(PLAN):
        raise ValueError("Outstanding cohort changed")
    return rows


def face(raw):
    for table in ET.fromstring(raw).iterfind(".//{*}table"):
        lines = []
        for tr in table.iterfind(".//{*}tr"):
            cells = [
                " ".join(
                    "".join(td.itertext())
                    .replace("\u200b", "")
                    .replace("\ufeff", "")
                    .split()
                )
                for td in tr.iterfind("./{*}td")
            ]
            cells = [v for v in cells if v and v not in ("$", ")", "(")]
            if len(cells) < 3 or (
                not lines and cells[0].strip(":").lower() != "total assets"
            ):
                continue
            if not re.fullmatch("[0-9,$. —–-]+", cells[-1]):
                continue
            lines.append(cells)
            if re.fullmatch(
                "total liabilities|total liabilities and (?:stock|share)holders.*",
                cells[0],
                re.IGNORECASE,
            ):
                return lines
    raise ValueError("Missing comparative face")


def extract(folder, docs):
    result = {}
    for row in cohort():
        cik = int(row["cik"])
        for acc in (row["annual"] + "|" + row["cash"]).strip("|").split("|"):
            raw = (folder / (acc + ".htm")).read_bytes()
            if hashlib.sha256(raw).hexdigest() != docs[acc]["sha256"]:
                raise ValueError("SEC source drift")
            entry = {"sha256": docs[acc]["sha256"]}
            if acc == row["annual"].split("|")[-1] and cik in PLAN:
                entry["rows"] = face(raw)[: PLAN[cik][0] + 1]
            if cik in NOTES and acc == (
                row["cash"].split("|")[0]
                if cik == 61004
                else row["annual"].split("|")[-1]
            ):
                parser = FilingText()
                parser.feed(raw.decode("utf8"))
                text = " ".join(" ".join(parser.parts).replace("\u200b", "").split())
                marker = NOTES[cik]
                pos = text.index(marker)
                entry["note"] = text[
                    max(0, pos - 450 if cik in ACCRUALS else pos - 120) : pos
                    + len(marker)
                    + 40
                ]
            result[acc] = entry
    return result


def interval(cik, entry, docs):
    end, skip, borrowings, uncertain = PLAN[cik]
    lines = entry["rows"]
    if len(lines) != end + 1 or not lines[end][0].lower().startswith("total "):
        raise ValueError("Missing total")
    unit = 1000 if cik in THOUSANDS else 1
    bounds = []
    for column, doc in enumerate(reversed(docs)):

        def amount(i, col=column):
            v = lines[i][col + 1].strip().replace(",", "")
            if v in ("-", "–", "—"):
                return 0
            if not v.isdigit():
                raise ValueError("Unexpected face cell")
            return int(v)

        assets = amount(0)
        parts = set(range(1, end)) - set(skip)
        gap = sum(amount(i) for i in parts) - amount(end)
        if cik == 1589150 and column == 0 and gap == -2:
            return None
        if (
            assets * unit != primary.amount(doc, "Assets")
            or gap != 0
            or set(borrowings) & set(uncertain)
            or not set(borrowings + uncertain) <= parts
        ):
            raise ValueError(f"Unreconciled face {cik}")
        other = 0
        if cik in ACCRUALS:
            line, components, index = ACCRUALS[cik]
            if (
                sum(pair[column] for pair in components) != amount(line)
                or line in borrowings + uncertain
            ):
                raise ValueError("Accrual mismatch")
            other = components[index][column] + 1
        minimum = sum(max(0, amount(i) - 1) for i in borrowings)
        maximum = sum(amount(i) + 1 for i in borrowings + uncertain) + other
        if (
            cik == 1807887
            and column == 0
            and (amount(7) != 362500 + 613985 + 2850000 - 21875 or amount(8) != 751000)
        ):
            raise ValueError("Past due amount is only part of the principal")
        bounds.append(
            (Decimal(minimum) / (assets + 1), Decimal(maximum) / (assets - 1))
        )
    return bounds[0][0] - bounds[1][1], bounds[0][1] - bounds[1][0]


def render(data, docs):
    previous = {
        r["cik"]: r
        for r in json.loads((ROOT / "review.json").read_text())["rows"]
        if r["evidence"]
    }
    locked = {r["cik"]: r for r in join(load("predictions"), load("labels"))}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(
        [
            "cik",
            "conditional",
            "new_evidence",
            "debt_change_low_pp",
            "debt_change_high_pp",
            "remaining_conditions",
            "next_check",
            "annual",
            "source",
            "additional_source",
        ]
    )
    for r in cohort():
        cik = int(r["cik"])
        prior, acc = r["annual"].split("|")
        extra = r["cash"].split("|")[0] if r["cash"] else ""
        pair = [docs[prior], docs[acc]]
        if (
            not 350
            <= (
                date.fromisoformat(pair[1]["period"])
                - date.fromisoformat(pair[0]["period"])
            ).days
            <= 378
        ):
            raise ValueError("Period drift")
        for a in (r["annual"] + "|" + r["cash"]).strip("|").split("|"):
            if docs[a]["cik"] != r["cik"] or data[a]["sha256"] != docs[a]["sha256"]:
                raise ValueError("Source drift")
        if (
            cik in NOTES
            and NOTES[cik] not in data[extra if cik == 61004 else acc]["note"]
        ):
            raise ValueError("Note drift")
        row = locked[r["cik"]]
        detail, _, _ = followup.assess(row, docs, previous[r["cik"]])
        cond = dict(e.split("=") for e in row["conditions"].split("|"))
        if detail["new_from_locked"]:
            cond.update(e.split("=") for e in detail["new_from_locked"].split("|"))
        if r["finding"] == "DEBT_INCREASE_EXCLUDED":
            cond[DEBT] = "FALSE"
        if resolve(cond) != "UNKNOWN" or {
            k for k, v in cond.items() if v == "UNKNOWN"
        } != set(r["remaining"].split("|")):
            raise ValueError("Unexpected previous conditions")
        changes = []
        low = high = ""
        bounds = interval(cik, data[acc], pair) if cik in PLAN else None
        if cik in PLAN and bounds is None:
            changes.append("UNRECONCILED_USD_2")
        if bounds is not None:
            l, h = bounds
            low, high = f"{l * 100:.4f}", f"{h * 100:.4f}"
            if l > Decimal("0.1000000001") or h < Decimal("0.0999999999"):
                cond[DEBT] = "TRUE" if l > Decimal("0.1") else "FALSE"
                changes.append("DEBT_" + cond[DEBT])
        if cik == 1130166:
            cond[followup.REV] = "FALSE"
            changes.append("COMPARATIVE_REVENUE")
        if cik == 61004:
            if primary.amount(docs[extra], primary.OCF, (80, 100)) != 340000:
                raise ValueError("Quarterly inflow changed")
            cond[FCF] = "FALSE"
            changes.append("SEGMENT_DASH_SCENARIO")
        if cik in (1410738, 1517681):
            changes.append("ZERO_BASE_CONFIRMED")
        unresolved = sorted(k for k, v in cond.items() if v == "UNKNOWN")
        outcome = resolve(cond)
        action = (
            "CONFIRM_ASSUMPTIONS"
            if outcome != "UNKNOWN"
            else "CHECK_FACE_TOTAL"
            if "UNRECONCILED_USD_2" in changes
            else "RECONCILE_FINANCING"
            if DEBT in unresolved
            else "CHECK_INVESTING_BREAKDOWN"
            if FCF in unresolved
            else "UNDEFINED_GROWTH"
            if cik in (1410738, 1517681)
            else "CHECK_TOTAL_REVENUE"
            if followup.REV in unresolved and r["follow_up"] != "UNDEFINED_GROWTH"
            else r["follow_up"]
        )
        w.writerow(
            [
                r["cik"],
                outcome,
                "|".join(changes),
                low,
                high,
                "|".join(unresolved),
                action,
                r["annual"],
                docs[acc]["url"],
                docs[extra]["url"] if extra else "",
            ]
        )
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    docs = primary.read()
    if primary.digest(FILE) != PIN:
        raise SystemExit("Comparative evidence drift")
    data = json.loads(gzip.decompress(FILE.read_bytes()))
    if args.html and extract(args.html, docs) != data:
        raise SystemExit("Primary filings differ")
    if render(data, docs) != (ROOT / "targeted.csv").read_text():
        raise SystemExit("Conditional classifications differ")


if __name__ == "__main__":
    main()
