"""Reconcile consolidated SEC USD observations with the issuer's Inline XBRL."""

import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree as ET


def inline_index(raw, cik):
    index = defaultdict(dict)
    if len(raw) > 24_000_000 or b"<!ENTITY" in raw or b"<!DOCTYPE" in raw:
        return index
    try:
        tree = ET.fromstring(raw)
    except ET.ParseError:
        return index
    contexts = {}
    units = {}
    for unit in tree.iterfind(".//{*}unit"):
        if len(unit) == 1 and unit[0].text in ("iso4217:USD", "xbrli:shares"):
            units[unit.get("id")] = unit[0].text.split(":")[-1]
    for ctx in tree.iterfind(".//{*}context"):
        if any(ctx.find(".//{*}" + tag) is not None for tag in ("segment", "scenario")):
            continue
        if (ctx.findtext(".//{*}identifier") or "").zfill(10) != cik:
            continue
        contexts[ctx.get("id")] = (
            ctx.findtext(".//{*}startDate"),
            ctx.findtext(".//{*}endDate") or ctx.findtext(".//{*}instant"),
        )
    for el in tree.iterfind(".//{*}nonFraction"):
        ref = el.get("contextRef")
        if ref not in contexts or el.get("unitRef") not in units:
            continue
        value = "".join(el.itertext()).strip()
        fmt = el.get("format", "").split(":")[-1].lower()
        if fmt in ("zerodash", "numdash", "fixed-zero") and value in ("-", "–", "—"):
            value = "0"
        elif fmt not in ("", "numdotdecimal", "num-dot-decimal"):
            continue
        if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", value):
            continue
        try:
            scale = int(el.get("scale", "0"))
            if abs(scale) > 12:
                continue
            amount = Decimal(value.replace(",", "")).scaleb(scale)
            if el.get("sign") == "-":
                amount = -amount
            index[(el.get("name"), units[el.get("unitRef")], *contexts[ref])][
                amount
            ] = ref
        except (ValueError, InvalidOperation):
            continue
    return index
