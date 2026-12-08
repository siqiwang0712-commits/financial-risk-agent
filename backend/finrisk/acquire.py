"""Source selection for the workspace. Annual facts stay bound to the chosen filing."""

import hashlib
import json
import re
from collections import defaultdict
from datetime import UTC, date, datetime
from html.parser import HTMLParser
from pathlib import Path

from .domain import Evidence
from .inline import inline_index
from .supplements import exhibit, extract_sector, updates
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
    if not matches and len(key) >= 3:
        matches = {
            client._normalize_cik(r["cik_str"])
            for r in rows
            if re.match(re.escape(key) + r"\b", r["title"], re.IGNORECASE)
        }
    if len(matches) != 1:
        raise SelectionError(
            "Company name is ambiguous or unknown. Supply an exact ticker or CIK."
        )
    return matches.pop()


def annual(
    client: SecClient,
    query,
    year=None,
    accession=None,
    *,
    progress=lambda _: None,
    as_of=None,
):
    cik = resolve(client, query)
    sub = client.submissions(cik)
    cutoff = date.fromisoformat(as_of) if as_of else date.max
    try:
        raw = client.companyfacts(cik)
    except (OSError, RuntimeError):
        raw = {"cik": cik, "facts": {}}

    if any(client._normalize_cik(x["cik"]) != cik for x in (sub, raw)):
        raise SelectionError("SEC issuer identifiers disagree.")
    recent = sub["filings"]["recent"]
    filings = {}
    amendments = []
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
            or filed > cutoff
            or filed < end
        ):
            continue
        if accession and acc != accession and end.year == year:
            continue
        if year and end.year > year:
            continue
        if form == "10-K/A" and not accession:
            amendments.append(
                {
                    "accession": acc,
                    "period": str(end),
                    "filed": str(filed),
                    "url": f"{SEC_ARCHIVES}/{int(cik)}/{acc.replace('-', '')}/{doc}",
                    "form": form,
                }
            )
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
    progress("Normalizing financial facts")
    gaap = raw["facts"].get("us-gaap", {})
    for amendment in sorted(amendments, key=lambda r: r["filed"]):
        # Many amendments only add signatures or governance disclosures.
        if (
            amendment["period"] == filing["period"]
            and amendment["filed"] >= filing["filed"]
            and all(
                any(
                    x.get("accn") == amendment["accession"]
                    and x.get("end") == filing["period"]
                    for x in gaap.get(k, {}).get("units", {}).get("USD", [])
                )
                for k in (
                    "Assets",
                    "NetIncomeLoss",
                    "NetCashProvidedByUsedInOperatingActivities",
                )
            )
        ):
            filing = filings[fy] = amendment
    pages = {}
    index = {}
    digest = None
    statement_url = filing["url"]
    exhibit_digest = None
    try:
        html = client.get_bytes(filing["url"])
        digest = hashlib.sha256(html).hexdigest()
        index = inline_index(html, cik)
        if not any(
            k == "us-gaap:Assets" and e == filing["period"] for k, u, s, e in index
        ) and (
            6000 <= int(sub.get("sic") or 0) < 6500 or b"EXHIBIT 13" in html.upper()
        ):
            try:
                found = exhibit(client, filing, cik, html)
                if found:
                    index, statement_url, extra = found
                    exhibit_digest = hashlib.sha256(extra).hexdigest()
            except (ValueError, RuntimeError, OSError):
                pass
        parser = FilingText()
        parser.feed(html.decode("utf-8", "replace"))
        body = " ".join(" ".join(parser.parts).split())
        pages = {
            i + 1: body[j : j + 6000] for i, j in enumerate(range(0, len(body), 6000))
        }
    except (OSError, RuntimeError, ValueError):
        pass
    prior = filings.get(fy - 1)
    if prior and prior["filed"] > filing["filed"]:
        prior = None
    if (
        prior
        and not 350
        <= (
            date.fromisoformat(filing["period"]) - date.fromisoformat(prior["period"])
        ).days
        <= 378
    ):
        prior = None

    # Normalize the year to period end only after binding all issuer/filing fields.
    # Prefer comparative columns from the selected report as one coherent vintage.
    def extract(report, period):
        bound = {}
        for k, concept in gaap.items():
            unit = "shares" if k == "CommonStockSharesOutstanding" else "USD"
            rows = [
                dict(v, fy=int(period[:4]))
                for v in concept["units"].get(unit, [])
                if v.get("accn") == report["accession"]
                and v.get("end") == period
                and v.get("filed") == report["filed"]
                and v.get("form") == report["form"]
                and not v.get("segment")
                and not v.get("dimensions")
            ]
            if rows:
                bound[k] = {"units": {unit: rows}}
        if report is filing:
            # Fill missing standard concepts only from an unambiguous consolidated context.
            for (concept, unit, start, end), amounts in index.items():
                if (
                    not concept
                    or not concept.startswith("us-gaap:")
                    or end != period
                    or len(amounts) != 1
                ):
                    continue
                tag = concept.split(":")[1]
                if tag in gaap and tag in bound:
                    continue
                row = {
                    "fy": int(period[:4]),
                    "fp": "FY",
                    "form": report["form"],
                    "filed": report["filed"],
                    "accn": report["accession"],
                    "end": end,
                    "val": float(next(iter(amounts))),
                }
                if start:
                    row["start"] = start
                bound.setdefault(tag, {"units": {}})["units"].setdefault(
                    unit, []
                ).append(row)
        return parse_companyfacts(
            {"cik": cik, "facts": {"us-gaap": bound}}, [int(period[:4])]
        )

    values = extract(filing, filing["period"])
    comparative = False
    changed = []
    # High-volume filers can exhaust the submissions window before the prior 10-K.
    # Only admit a unique comparative fiscal end in this exact accession.
    if not prior:
        periods = {
            end
            for (tag, unit, start, end), v in index.items()
            if tag == "us-gaap:Assets"
            and unit == "USD"
            and not start
            and end
            and len(v) == 1
            and 350
            <= (date.fromisoformat(filing["period"]) - date.fromisoformat(end)).days
            <= 378
            and end.startswith(str(fy - 1))
        }
        if len(periods) == 1:
            end = periods.pop()
            if {"total_assets", "net_income"} <= {
                v.line_item for v in extract(filing, end) if not v.restated
            }:
                prior = filings[fy - 1] = {
                    **filing,
                    "period": end,
                    "comparative_only": True,
                }
    if prior:
        old = extract(prior, prior["period"])
        latest = extract(filing, prior["period"])
        comparative = all(
            any(v.line_item == k for v in latest)
            for k in ("total_assets", "net_income")
        )
        if comparative:
            original = {v.line_item: v.value for v in old}
            changed = [
                v.line_item
                for v in latest
                if v.line_item in original and v.value != original[v.line_item]
            ]
        values += latest if comparative else old
    figures = defaultdict(dict)
    refs = defaultdict(list)
    conflicts = []
    facts = []
    for v in values:
        if v.source_type == "sec_xbrl_derived":
            continue
        source = filing if v.accession == filing["accession"] else prior
        concept = f"{v.taxonomy}:{v.concept}"
        matches = (
            index.get((concept, v.original_unit, v.period_start, v.period_end), {})
            if source is filing
            else {}
        )
        if v.restated or (matches and (len(matches) != 1 or v.value not in matches)):
            conflicts.append(f"{v.fiscal_year} {v.line_item}")
            continue
        context = matches.get(v.value)
        fact_url = statement_url if context else source["url"]
        figures[v.fiscal_year][v.line_item] = v.value
        facts.append(
            {
                "issuer": cik,
                "filed": source["filed"],
                "verified": bool(context),
                "currency": "USD" if v.original_unit == "USD" else None,
                "amended": source["form"].endswith("/A"),
                "item": v.line_item,
                "amount": v.value,
                "concept": concept,
                "context": context,
                "start": v.period_start,
                "end": v.period_end,
                "unit": v.original_unit,
                "accession": v.accession,
                "url": fact_url,
            }
        )
        refs[v.line_item].append(
            Evidence(
                fact_url,
                0,
                v.source_text,
                v.fiscal_year,
                value=v.value,
                unit=v.original_unit,
                source="SEC Inline XBRL" if context else "SEC Company Facts",
                period=v.period_end,
                verified=bool(context),
                verification_status="verified" if context else "located",
            )
        )
    derivations = []
    for y, amounts in figures.items():

        def derive(key, left, right, sign=1, amounts=amounts, y=y):
            amounts[key] = amounts[left] + sign * amounts[right]
            refs[key] = [
                e for item in (left, right) for e in refs[item] if e.fiscal_year == y
            ] + [e for e in refs[key] if e.fiscal_year != y]
            derivations.append(
                f"{y} {key} = {left} {'+' if sign == 1 else '-'} {right}"
            )

        if (
            "gross_profit" not in amounts
            and {"revenue", "cost_of_revenue"} <= amounts.keys()
        ):
            derive("gross_profit", "revenue", "cost_of_revenue", -1)
        # LongTermDebt includes current maturities, but excludes short borrowings.
        short = next(
            (
                f
                for f in facts
                if f["item"] == "short_term_debt" and f["end"][:4] == str(y)
            ),
            None,
        )
        if short and short["concept"].endswith(":LongTermDebtCurrent"):
            amounts.pop("short_term_debt")
        if "short_term_debt" not in amounts and "commercial_paper" in amounts:
            amounts["short_term_debt"] = amounts["commercial_paper"]
            refs["short_term_debt"] = [
                e for e in refs["short_term_debt"] if e.fiscal_year != y
            ] + [e for e in refs["commercial_paper"] if e.fiscal_year == y]
        if "total_debt" in amounts:
            amounts["term_debt"] = amounts.pop("total_debt")
            refs["term_debt"].extend(
                e for e in refs["total_debt"] if e.fiscal_year == y
            )
        elif {"current_maturities", "long_term_debt"} <= amounts.keys():
            derive("term_debt", "current_maturities", "long_term_debt")
        if "term_debt" in amounts and "short_term_debt" in amounts:
            derive("total_debt", "term_debt", "short_term_debt")
        elif (
            "current_maturities" in amounts
            and "long_term_debt" in amounts
            and "short_term_debt" not in amounts
        ):
            amounts["short_term_debt"] = amounts["current_maturities"]
        elif "short_term_debt" in amounts and "long_term_debt" in amounts:
            # Without a current-maturity amount the two components are incomplete.
            amounts["borrowings"] = amounts.pop("short_term_debt")
    if not figures[fy]:
        raise SelectionError("No compatible USD facts in the selected annual filing.")
    series = []
    for year_key in range(fy, fy - 5, -1):
        vintage = filings.get(year_key)
        if not vintage or vintage["filed"] > filing["filed"]:
            continue
        entries = extract(vintage, vintage["period"]) if year_key < fy - 1 else []
        data = figures.get(year_key) or {
            v.line_item: v.value
            for v in entries
            if not v.restated and v.source_type != "sec_xbrl_derived"
        }
        if not data:
            continue
        src = filing if year_key == fy - 1 and comparative else vintage
        series.append(
            {
                "period": vintage["period"],
                "accession": src["accession"],
                "filed": src["filed"],
                "url": src["url"],
                "figures": {
                    k: data.get(k)
                    for k in (
                        "revenue",
                        "net_income",
                        "operating_cash_flow",
                        "operating_income",
                        "total_assets",
                        "total_liabilities",
                        "cash",
                    )
                },
            }
        )
    sic = int(sub.get("sic") or 0)
    sector = []
    if 6000 <= sic < 6500:
        for period in [filing["period"]] + ([prior["period"]] if prior else []):
            sector.extend(extract_sector(index, period, filing, cik, statement_url))
    cutoff_day = as_of or (
        filing["filed"] if year or accession else datetime.now(UTC).date().isoformat()
    )
    recent_updates = updates(client, recent, cik, filing, cutoff_day, FilingText)
    meta = {
        "source": "SEC",
        "cik": cik,
        **filing,
        "conflicting_facts": conflicts,
        "previous": prior,
        "entity_type": "financial_institution"
        if 6000 <= sic < 6800
        else "industrial"
        if 2000 <= sic < 4000
        else "non_manufacturer",
        "sic": sic,
        "history": series,
        "as_of": cutoff_day,
        "statement_url": statement_url,
        "exhibit_sha256": exhibit_digest,
        "sector_facts": sector,
        "updates": recent_updates,
        "facts": facts,
        "derivations": derivations,
        "comparative_columns": comparative,
        "changed_comparatives": changed,
        "amendments": [a for a in amendments if a["period"] == filing["period"]],
        "html_sha256": digest,
        "text_unavailable": not pages,
        "text_locator": "HTML text blocks of 6000 characters, not PDF pages",
    }
    return sub["name"], fy, figures[fy], figures.get(fy - 1), dict(refs), meta, pages
