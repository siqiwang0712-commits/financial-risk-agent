"""Source selection for the workspace. Annual facts stay bound to the chosen filing."""

import json
import re
from collections import defaultdict
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from .domain import Evidence
from .xbrl import SEC_ARCHIVES, SecClient, parse_companyfacts

CACHE = json.loads(Path(__file__).with_name("filings.json").read_text())
ALIASES = {
    "apple": "AAPL",
    "apple inc": "AAPL",
    "microsoft": "MSFT",
    "microsoft corporation": "MSFT",
    "ford": "F",
    "ford motor company": "F",
}


class SelectionError(ValueError):
    pass


def cached(query, year=None):
    key = ALIASES.get(query.casefold().rstrip("."), query.upper())
    rows = [
        r
        for r in CACHE
        if key in (r["ticker"], r["cik"], r["cik"].lstrip("0"), r["accession"])
        and (year is None or int(r["period"][:4]) == year)
    ]
    if not rows:
        raise SelectionError(
            "No matching cached filing. Check the ticker and year, use SEC or upload a PDF."
        )
    row = max(rows, key=lambda r: r["period"])
    fy = int(row["period"][:4])
    current = {}
    refs = {}
    for name, val, concept in zip(
        ("current_assets", "current_liabilities"),
        row["values"],
        ("AssetsCurrent", "LiabilitiesCurrent"),
    ):
        if val is not None:
            current[name] = val
            refs[name] = [
                Evidence(
                    row["url"],
                    0,
                    f"us-gaap:{concept}={val} USD",
                    fy,
                    value=val,
                    unit="USD",
                    period=row["period"],
                    verification_status="cached",
                )
            ]
    if not current:
        raise SelectionError(
            "The cache has no usable amounts for this filing. Upload a statement or use SEC."
        )
    return (
        row["ticker"],
        fy,
        current,
        None,
        refs,
        {"source": "cache", **{k: v for k, v in row.items() if k != "values"}},
        {},
    )


class FilingText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []
        self.size = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "ix:header", "ix:hidden"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "ix:header", "ix:hidden"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden and self.size < 1500000:
            self.parts.append(data)
            self.size += len(data)


def resolve(client, query):
    if query.isascii() and query.isdigit() and len(query) <= 10:
        return client._normalize_cik(query)
    key = ALIASES.get(query.casefold().rstrip("."), query)
    rows = client.get_json("https://www.sec.gov/files/company_tickers.json").values()
    matches = {
        client._normalize_cik(r["cik_str"])
        for r in rows
        if key.casefold() in (r["ticker"].casefold(), r["title"].casefold())
    }
    if len(matches) != 1:
        raise SelectionError(
            "Company name is ambiguous or unknown. Supply an exact ticker or CIK."
        )
    return matches.pop()


def annual(client: SecClient, query, year=None, accession=None):
    cik = resolve(client, query)
    sub = client.submissions(cik)
    raw = client.companyfacts(cik)
    if any(client._normalize_cik(x["cik"]) != cik for x in (sub, raw)):
        raise SelectionError("SEC issuer identifiers disagree.")
    recent = sub["filings"]["recent"]
    filings = {}
    if accession:
        if accession not in recent["accessionNumber"]:
            raise SelectionError("No matching accession in recent filings.")
        selected = date.fromisoformat(
            recent["reportDate"][recent["accessionNumber"].index(accession)]
        ).year
        if year and selected != year:
            raise SelectionError("Accession and period disagree.")
        year = selected
    for i, form in enumerate(recent["form"]):
        if form not in ("10-K", "10-K/A"):
            continue
        end = date.fromisoformat(recent["reportDate"][i])
        filed = date.fromisoformat(recent["filingDate"][i])
        acc = recent["accessionNumber"][i]
        doc = recent["primaryDocument"][i]
        if (
            not re.fullmatch(r"\d{10}-\d{2}-\d{6}", acc)
            or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.-]{0,240}\.html?", doc, re.IGNORECASE
            )
            or filed < end
        ):
            continue
        if accession and acc != accession and end.year == year:
            continue
        if year and end.year > year:
            continue
        if end.year not in filings or filed.isoformat() > filings[end.year]["filed"]:
            filings[end.year] = {
                "period": str(end),
                "filed": str(filed),
                "accession": acc,
                "form": form,
                "url": f"{SEC_ARCHIVES}/{int(cik)}/{acc.replace('-', '')}/{doc}",
            }
    fy = year or max(filings, default=0)
    if fy not in filings or (accession and filings[fy]["accession"] != accession):
        raise SelectionError(
            "No matching annual filing. Quarterly and annual figures cannot be combined."
        )
    filing = filings[fy]
    # Filter before alias resolution so an amendment or another context cannot win by date.
    for taxonomy in raw["facts"].values():
        for concept in taxonomy.values():
            units = concept["units"]
            concept["units"] = {
                "USD": [
                    v
                    for v in units.get("USD", [])
                    if any(
                        v.get("accn") == r["accession"]
                        and v.get("end") == r["period"]
                        and v.get("filed") == r["filed"]
                        and v.get("form") == r["form"]
                        for y, r in filings.items()
                        if y in (fy, fy - 1)
                    )
                ]
            }
    values = parse_companyfacts(raw, [fy, fy - 1])
    figures = defaultdict(dict)
    refs = defaultdict(list)
    conflicts = []
    for v in values:
        if v.restated:
            conflicts.append(v.line_item)
            continue
        if v.source_type == "sec_xbrl_derived":
            continue
        figures[v.fiscal_year][v.line_item] = v.value
        refs[v.line_item].append(
            Evidence(
                filings[v.fiscal_year]["url"],
                0,
                v.source_text,
                v.fiscal_year,
                value=v.value,
                unit="USD",
                period=v.period_end,
                verification_status="located",
            )
        )
    if not figures[fy]:
        raise SelectionError(
            "No compatible USD facts in that accession. Try the original filing or a PDF."
        )
    meta = {
        "source": "SEC",
        "cik": cik,
        **filing,
        "conflicting_facts": conflicts,
        "previous": filings.get(fy - 1),
    }
    pages = {}
    try:
        parser = FilingText()
        parser.feed(client.get_bytes(filing["url"]).decode("utf-8", "replace"))
        body = " ".join(" ".join(parser.parts).split())
        pages = {
            i + 1: body[j : j + 6000] for i, j in enumerate(range(0, len(body), 6000))
        }
    except (OSError, RuntimeError, ValueError):
        meta["text_unavailable"] = True
    meta["text_locator"] = "HTML text blocks of 6000 characters, not PDF pages"
    return sub["name"], fy, figures[fy], figures.get(fy - 1), dict(refs), meta, pages
