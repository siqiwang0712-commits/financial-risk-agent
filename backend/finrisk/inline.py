"""Reconcile consolidated SEC USD observations with the issuer's Inline XBRL."""

import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree as ET


def inline_index(raw, cik, *, resources=None):
    index = defaultdict(dict)
    if len(raw) > 24_000_000 or b"<!ENTITY" in raw or b"<!DOCTYPE" in raw:
        return index
    try:
        tree = ET.fromstring(raw)
        registry = tree
        if resources and tree.find(".//{*}context") is None:
            if (
                len(resources) > 24_000_000
                or b"<!ENTITY" in resources
                or b"<!DOCTYPE" in resources
            ):
                return index
            registry = ET.fromstring(resources)
    except ET.ParseError:
        return index
    accuracy = defaultdict(dict)
    contexts = {}
    units = {}
    for unit in registry.iterfind(".//{*}unit"):
        if len(unit) == 1 and unit[0].text in ("iso4217:USD", "xbrli:shares"):
            units[unit.get("id")] = unit[0].text.split(":")[-1]
    for ctx in registry.iterfind(".//{*}context"):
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
            key = (el.get("name"), units[el.get("unitRef")], *contexts[ref])
            digits = el.get("decimals", "")
            places = int(digits) if re.fullmatch(r"-?\d{1,2}", digits) else None
            if amount not in index[key] or (
                places is not None
                and (accuracy[key][amount] is None or places > accuracy[key][amount])
            ):
                index[key][amount] = ref
                accuracy[key][amount] = places
        except (ValueError, InvalidOperation):
            continue
    # A precise value can also appear in a rounded summary. Never use scale as
    # declared accuracy or discard two contradictory observations of equal precision.
    for key, precisions in accuracy.items():
        if (
            len(precisions) < 2
            or None in precisions.values()
            or any(abs(d) > 12 for d in precisions.values())
            or any(v.adjusted() > 14 for v in precisions)
        ):
            continue
        best = max(precisions, key=precisions.get)
        if all(
            precisions[best] > d
            and abs(best - other) < Decimal("0.5").scaleb(-d)
            and other % Decimal(1).scaleb(-d) == 0
            for other, d in precisions.items()
            if other != best
        ):
            index[key] = {best: index[key][best]}
    return index
