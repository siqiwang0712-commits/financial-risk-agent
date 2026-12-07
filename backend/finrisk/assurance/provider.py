"""Strict normalized provider comparison. No transport or issuer authentication."""

import re
from datetime import date
from decimal import Decimal
from urllib.parse import urlsplit

FIELDS = {
    "cik",
    "accession",
    "filed",
    "period",
    "currency",
    "unit",
    "concept",
    "restated",
    "value",
    "source",
    "provider",
}


def compare_fact(sec: dict, candidate: dict) -> tuple[str, ...]:
    for row in (sec, candidate):
        if (
            set(row) != FIELDS
            or type(row["restated"]) is not bool
            or any(
                not isinstance(row[k], str)
                or not row[k].strip()
                or row[k] != row[k].strip()
                for k in FIELDS - {"restated"}
            )
        ):
            raise ValueError("incomplete normalized fact")
        if (
            not re.fullmatch(r"[0-9]{10}", row["cik"])
            or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", row["accession"])
            or not re.fullmatch("[A-Z]{3}", row["currency"])
            or date.fromisoformat(row["filed"]) < date.fromisoformat(row["period"])
            or not re.fullmatch(r"-?[0-9]{1,32}(?:\.[0-9]{1,16})?", row["value"])
        ):
            raise ValueError("invalid identity, date or decimal")
        u = urlsplit(row["source"])
        prefix = f"/Archives/edgar/data/{int(row['cik'])}/{row['accession'].replace('-', '')}/"
        if (
            u.scheme != "https"
            or u.netloc != "www.sec.gov"
            or not u.path.startswith(prefix)
            or not re.fullmatch(r"[A-Za-z0-9_.-]*", u.path[len(prefix) :])
            or ".." in u.path
            or u.query
            or u.fragment
        ):
            raise ValueError("unbound SEC archive reference")
    if sec["provider"] != "SEC":
        raise ValueError("require SEC reference")
    mismatches = {k for k in FIELDS - {"provider", "value"} if sec[k] != candidate[k]}
    if Decimal(sec["value"]) != Decimal(candidate["value"]):
        mismatches.add("value")
    return tuple(sorted(mismatches))
