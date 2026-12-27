"""Recover a missing reported capital expenditure from an SEC cash-flow statement."""

import hashlib
import re
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree as ET

from .domain import FinancialValue
from .inline import reconcile
from .xbrl import SEC_ARCHIVES

TAG = "PaymentsToAcquireProductiveAssets"
FIELD = "capital_expenditure"
VERSION = "sec-cash-statement/v1"
LABELS = {
    "capital expenditures",
    "capital spending",
    "payments for capital expenditures",
    "expenditures for property, plant and equipment",
    "expenditures for property, plant, and equipment",
    "additions of property and equipment",
    "purchase of property, plant and equipment",
    "purchase of property, plant, and equipment",
    "purchase of property and equipment",
    "capital additions",
    "purchases of property, plant and equipment",
    "purchases of property and equipment",
    "acquisition of property, plant and equipment",
    "additions to property, plant and equipment",
    "purchases of property, plant, and equipment",
}
TITLE = r"(?:consolidated )?statements? of cash flows"


def _xml(raw):
    if (
        len(raw) > 2_000_000
        or b"<!ENTITY" in raw
        or b"<!DOCTYPE" in raw
        or b"\x00" in raw
    ):
        raise ValueError("Invalid statement")
    return ET.fromstring(raw)


def statement_file(raw):
    names = [
        row.findtext("HtmlFileName", "")
        for row in _xml(raw).findall("./MyReports/Report")
        if row.findtext("MenuCategory") == "Statements"
        and re.fullmatch(TITLE, row.findtext("ShortName", "").lower())
    ]
    if len(names) != 1 or not re.fullmatch(r"R[1-9][0-9]{0,4}\.htm", names[0]):
        return None
    return names[0]


def _text(cell):
    return " ".join(" ".join(cell.itertext()).split())


def statement_amount(raw, period):
    """Read only one annual USD table, first period column and an explicit payment."""
    if len(raw) > 2_000_000 or raw.count(b'<table class="report"') != 1:
        return None
    start = raw.index(b'<table class="report"')
    end = raw.find(b"</table>", start)
    if end < start:
        return None
    try:
        table = _xml(
            raw[start : end + 8].replace(b"<br>", b"<br/>").replace(b"&nbsp;", b" ")
        )
    except ET.ParseError:
        return None
    rows = table.findall("tr")
    if len(rows) < 3:
        return None
    headings = rows[0].findall("th")
    dates = rows[1].findall("th")
    if len(headings) != 2 or not dates or _text(headings[1]) != "12 Months Ended":
        return None
    title = re.fullmatch(
        TITLE + r" - usd \(\$\)(?: \$ in (thousands|millions))?",
        _text(headings[0]).lower(),
    )
    day = date.fromisoformat(period)
    month = [
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ][day.month - 1]
    if (
        not title
        or _text(dates[0])
        not in (f"{month}. {day.day:02}, {day.year}", f"{month}. {day.day}, {day.year}")
        or any(h.get("colspan", "1") != "1" for h in dates)
    ):
        return None
    scale = {None: 1, "thousands": 1000, "millions": 1000000}[title[1]]
    matched = []
    for row in rows[2:]:
        cells = row.findall("td")
        if not cells:
            continue
        a = cells[0].find("a")
        if a is None:
            continue
        ref = a.get("onclick", "")
        label = _text(cells[0])
        if f"'defref_us-gaap_{TAG}'" not in ref:
            if label.lower() in LABELS:
                return None
            continue
        if (
            label.lower() not in LABELS
            or len(cells) != len(dates) + 1
            or any(c.get("colspan", "1") != "1" for c in cells)
        ):
            return None
        value = _text(cells[1])
        if not re.fullmatch(
            r"\((?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?\)", value
        ):
            return None
        matched.append((Decimal(value[1:-1].replace(",", "")) * scale, label))
    return matched[0] if len(matched) == 1 else None


def candidate(gaap, report, values, index):
    period = report["period"]
    by_field = {v.line_item: v for v, _ in values}
    ocf = by_field.get("operating_cash_flow")
    if (
        FIELD in by_field
        or not ocf
        or ocf.restated
        or ocf.value <= 0
        or not ocf.period_start
    ):
        return None
    if (
        not 350
        <= (date.fromisoformat(period) - date.fromisoformat(ocf.period_start)).days
        <= 378
    ):
        return None
    if not index.get(("us-gaap:" + ocf.concept, "USD", ocf.period_start, period)):
        return None
    if any(
        k
        in (
            "us-gaap:PaymentsToAcquirePropertyPlantAndEquipment",
            "us-gaap:PaymentsForAdditionsToPropertyPlantAndEquipment",
        )
        and e == period
        for k, _, _, e in index
    ):
        return None
    rows = [
        r
        for r in gaap.get(TAG, {}).get("units", {}).get("USD", [])
        if r.get("accn") == report["accession"]
        and r.get("end") == period
        and not r.get("segment")
        and not r.get("dimensions")
    ]
    if not rows or any(
        r.get("form") != report["form"]
        or r.get("filed") != report["filed"]
        or r.get("start") != ocf.period_start
        or r.get("fp") not in ("FY", None)
        or type(r.get("val")) not in (int, float)
        for r in rows
    ):
        return None
    amounts = {Decimal(str(r["val"])) for r in rows}
    match = reconcile(
        index.get(("us-gaap:" + TAG, "USD", ocf.period_start, period), ()), amounts
    )
    if (
        not match
        or not match[1]
        or len(amounts) != 1
        or not match[0].is_finite()
        or match[0] <= 0
    ):
        return None
    return match[0], match[1], ocf.period_start


def eligible(gaap, report, values, index):
    try:
        return candidate(gaap, report, values, index)
    except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
        return None


def recover(client, cik, report, values, index, gaap, learning, *, policy=None):
    """These two fetches share the existing budget. No direct or conflicting tag replacement."""
    proposal = eligible(gaap, report, values, index)
    if not proposal:
        return []
    if (
        learning
        and policy is None
        and not learning.reserve([FIELD], FIELD, FIELD, {"version": VERSION})
    ):
        return []
    amount, ctx, start = proposal
    acc = report["accession"]
    base = f"{SEC_ARCHIVES}/{int(cik)}/{acc.replace('-', '')}/"
    action = {
        "field": FIELD,
        "concept": TAG,
        "checks": ["CFL_002"],
        "method": VERSION,
        "url": base + "FilingSummary.xml",
        "status": "UNAVAILABLE",
    }
    if policy:
        action["policy"] = policy
    t = time.monotonic()
    try:
        summary = client.get_bytes(action["url"])
        action["summary_sha256"] = hashlib.sha256(summary).hexdigest()
        name = statement_file(summary)
        if not name:
            return [action]
        action["statement"] = base + name
        raw = client.get_bytes(action["statement"])
        action["statement_sha256"] = hashlib.sha256(raw).hexdigest()
        proof = statement_amount(raw, report["period"])
        if not proof:
            return [action]
        if proof[0] != amount or Decimal(str(float(amount))) != amount:
            action["status"] = "MISMATCH"
            return [action]
        action.update(
            status="VERIFIED", context=ctx, amount=float(amount), label=proof[1]
        )
        v = FinancialValue(
            line_item=FIELD,
            value=float(amount),
            fiscal_year=int(report["period"][:4]),
            statement="xbrl",
            document=f"SEC {report['form']} {acc}",
            page=0,
            source_text=f"us-gaap:{TAG}={amount:f} USD",
            confidence=0.99,
            source_type="sec_xbrl",
            taxonomy="us-gaap",
            concept=TAG,
            accession=acc,
            filed_at=report["filed"],
            period_start=start,
            period_end=report["period"],
            original_unit="USD",
            provenance_url=base,
        )
        values.append((v, {amount}))
    except (
        OSError,
        RuntimeError,
        AttributeError,
        TypeError,
        ValueError,
        ET.ParseError,
        LookupError,  # Unknown XML encoding in an optional SEC supplement.
        InvalidOperation,
    ):
        pass
    finally:
        if learning:
            learning.costs[FIELD] = min(60000, round(1000 * (time.monotonic() - t)))
    return [action]
