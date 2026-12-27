"""Independent SEC extracted-instance reader. No scoring code or review authority."""

import hashlib
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal
from xml.etree import ElementTree as ET

X = "{http://www.xbrl.org/2003/instance}"
VERSION = "sec-instance/v1"
# Only retain public, decision-relevant facts. Other facts cannot authorize a check.
FIELDS = {
    "current_assets",
    "current_liabilities",
    "inventory",
    "accounts_receivable",
    "cash",
    "total_assets",
    "total_liabilities",
    "shareholder_equity",
    "term_debt",
    "borrowings",
    "commercial_paper",
    "long_term_debt",
    "current_maturities",
    "operating_income",
    "revenue",
    "operating_cash_flow",
    "net_income",
    "capital_expenditure",
}


def packet(filing):
    actions = [a for a in filing.get("acquisition", []) if a["status"] == "VERIFIED"]
    if not filing.get("facts") or not actions:
        return None
    fields = {a["field"]: a.get("concept") for a in actions}
    facts = [
        {k: f[k] for k in ("item", "amount", "concept", "start")}
        for f in filing["facts"]
        if f["end"] == filing["period"]
        and f["unit"] == "USD"
        and f["context"]
        and f["accession"] == filing["accession"]
        and (f["item"] in fields or f["item"] in FIELDS)
    ]
    return {
        **{k: filing[k] for k in ("cik", "accession", "period", "url")},
        "fields": fields,
        "facts": facts,
    }


def instance_url(p):
    cik, acc = p["cik"], p["accession"]
    if not re.fullmatch(r"[0-9]{10}", cik) or not re.fullmatch(
        r"[0-9]{10}-[0-9]{2}-[0-9]{6}", acc
    ):
        raise ValueError("Invalid locator")
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    name = p["url"].removeprefix(base)
    if not p["url"].startswith(base) or not re.fullmatch(
        r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,160}\.html?", name
    ):
        raise ValueError("Unexpected SEC filing path")
    return base + name.rsplit(".", 1)[0] + "_" + name.rsplit(".", 1)[1] + ".xml"


def values(raw, cik, period):
    """Bind issuer, unsegmented period, US GAAP namespace and simple USD units."""
    if (
        len(raw) > 16_000_000
        or b"<!DOCTYPE" in raw
        or b"<!ENTITY" in raw
        or b"\0" in raw
        or b'xmlns:iso4217="http://www.xbrl.org/2003/iso4217"' not in raw
        or raw.count(b"xmlns:iso4217") != 1
    ):
        raise ValueError("Unsupported XML")
    root = ET.fromstring(raw)
    if root.tag != X + "xbrl":
        raise ValueError("Unexpected document")
    units = {
        u.get("id")
        for u in root.findall(X + "unit")
        if len(u) == 1 and u.findtext(X + "measure") == "iso4217:USD" and u.get("id")
    }
    contexts = {}
    ids = [node.get("id") for node in root if node.tag in (X + "unit", X + "context")]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError("Ambiguous identifiers")
    for ctx in root.findall(X + "context"):
        entity = ctx.find(X + "entity")
        span = ctx.find(X + "period")
        if entity is None or span is None or len(ctx) != 2 or len(entity) != 1:
            continue
        ident = entity.find(X + "identifier")
        if (
            ident is None
            or ident.text != cik
            or ident.get("scheme") != "http://www.sec.gov/CIK"
        ):
            continue
        if len(span) == 1 and span.findtext(X + "instant") == period:
            contexts[ctx.get("id")] = None
        elif len(span) == 2 and span.findtext(X + "endDate") == period:
            start = span.findtext(X + "startDate")
            if (
                start
                and 350
                <= (date.fromisoformat(period) - date.fromisoformat(start)).days
                <= 378
            ):
                contexts[ctx.get("id")] = start
    found = defaultdict(set)
    for node in root:
        ref = node.get("contextRef")
        m = re.fullmatch(
            r"\{http://fasb.org/us-gaap/[0-9]{4}(?:-\d\d-\d\d)?\}([A-Za-z0-9]+)",
            node.tag,
        )
        if m and ref in contexts and node.get("unitRef") in units:
            amount = node.text or ""
            found[("us-gaap:" + m[1], contexts[ref])].add(
                (Decimal(amount), node.get("decimals", ""))
                if re.fullmatch(r"-?[0-9]{1,30}(?:\.[0-9]{1,16})?", amount)
                else None
            )
    return found


def consistent(observations, expected):
    # Require an exact instance match at the finest published precision.
    # A second, coarser disclosure must be strictly within half its reporting unit.
    if not any(v == expected for v, _ in observations):
        return False
    if all(v == expected for v, _ in observations):
        return True
    precision = {}
    for amount, places in observations:
        if places == "INF":
            digits = 100
        elif re.fullmatch(r"-?[0-9]{1,2}", places):
            digits = int(places)
        else:
            return False
        precision[amount] = max(digits, precision.get(amount, -100))
    return all(
        digits < precision[expected]
        and abs(amount - expected) * 2 < Decimal(10) ** (-digits)
        for amount, digits in precision.items()
        if amount != expected
    )


def compare(p, raw):
    found = values(raw, p["cik"], p["period"])
    missing, conflicts, matched, rounded = set(), set(), set(), set()
    for f in p["facts"]:
        key = f["item"]
        numbers = found.get((f["concept"], f["start"]), set())
        if not numbers or None in numbers:
            missing.add(key)
        elif not consistent(numbers, Decimal(str(f["amount"]))):
            conflicts.add(key)
        elif key not in p["fields"] or f["concept"] == "us-gaap:" + str(
            p["fields"][key]
        ):
            matched.add(key)
            if len({v for v, _ in numbers}) > 1:
                rounded.add(key)
    missing.update(p["fields"].keys() - matched - conflicts)
    return {
        "version": VERSION,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "status": "CONFLICT"
        if conflicts
        else "INCOMPLETE"
        if missing or not matched
        else "CORROBORATED",
        "matched": sorted(matched),
        "rounded": sorted(rounded),
        "missing": sorted(missing),
        "conflicts": sorted(conflicts),
    }
