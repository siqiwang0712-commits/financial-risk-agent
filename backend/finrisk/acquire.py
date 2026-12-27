"""Source selection for the workspace. Annual facts stay bound to the chosen filing."""

import hashlib
import json
import re
import time
from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

from . import cash_evidence
from .banking import BANK_SICS
from .domain import Evidence
from .inline import inline_index, reconcile
from .screening import BALANCE_PROOF, COMPONENT_PROOF, LIQUIDITY_PROOF
from .xbrl import (
    CONCEPTS,
    INSTANT_ITEMS,
    SEC_ARCHIVES,
    SEC_BASE,
    SecClient,
    debt_derivations,
    debt_mismatch,
    reported_companyfacts,
)

CACHE = json.loads(Path(__file__).with_name("filings.json").read_text())
ALIASES = {
    "苹果": "AAPL",
    "苹果公司": "AAPL",
    "微软": "MSFT",
    "福特": "F",
    "家得宝": "HD",
    "home depot": "HD",
    "英伟达": "NVDA",
    "英特尔": "INTC",
    "特斯拉": "TSLA",
    "谷歌": "GOOGL",
    "亚马逊": "AMZN",
    "沃尔玛": "WMT",
    "可口可乐": "KO",
    "伯克希尔": "BRK-B",
    "苹果电脑": "AAPL",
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


def _period_facts(gaap, cik, report, period):
    """Bind an accession before normalizing fiscal years and collecting duplicates."""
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
    values = reported_companyfacts(
        {"cik": cik, "facts": {"us-gaap": bound}}, [int(period[:4])]
    )
    for v in values:
        entries = bound[v.concept]["units"][v.original_unit]
        amounts = {
            Decimal(str(row["val"]))
            for row in entries
            if row.get("start") == v.period_start
            and type(row.get("val")) in (int, float)
        }
        yield v, amounts


def recover_checks(
    client, cik, filing, values, index, bank, learning=None, *, cash_source=None
):
    """Try at most two missing current-period facts. Never overwrite observations."""
    from .banking import SPECS
    from .review_plan import schedule
    from .screening import evaluate_checks

    if not index or not callable(getattr(client, "get_json", None)):
        return []
    period = filing["period"]
    # Only request a tag if there is an issuer-level inline observation to verify.
    tags = set()
    for name, unit, start, end in index:
        if unit != "USD" or end != period or not name:
            continue
        try:
            if (
                start
                and not 350
                <= (date.fromisoformat(end) - date.fromisoformat(start)).days
                <= 378
            ):
                continue
        except ValueError:
            continue
        tags.add((name, not start))

    if learning:
        learning.start({**filing, "cik": cik}, bank)
    attempted = []
    for _ in range(2):
        known = {v.line_item: v.value for v, _ in values}
        if bank:
            checks = [
                {
                    "rule": spec[0],
                    "missing": [
                        k
                        for k in spec[1].split()
                        if not k.startswith("prior_") and k not in known
                    ],
                    "status": "open",
                }
                for spec in SPECS
            ]
        else:
            for item, parents in debt_derivations(known).items():
                known[item] = sum(known[k] for k in parents)
            checks = evaluate_checks(known)
        options = {}
        for q in checks:
            pending = []
            for field in q["missing"]:
                candidates = {
                    "short_term_debt": ("borrowings", "commercial_paper"),
                    "total_debt": ("term_debt", "borrowings", "commercial_paper"),
                }.get(field, (field,))
                for key in candidates:
                    aliases = [
                        tag
                        for tag in CONCEPTS.get(key, ())
                        if ("us-gaap:" + tag, key in INSTANT_ITEMS) in tags
                    ]
                    if (
                        key not in known
                        and len(aliases) == 1
                        and not any(a["field"] == key for a in attempted)
                    ):
                        options[key] = aliases[0]
                        pending.append(key)
                        break
            q["missing"] = pending
        scores, policy = learning.rank(options) if learning else ({}, {})
        tasks = schedule(checks, budget=1, scores=scores)
        if not tasks:
            break
        if learning:
            baseline = schedule(checks, budget=1)
            first = baseline[0]["field"]
            # A two-fetch statement may compete only with a single alternative
            # of equal coverage, never with two independently recoverable fields.
            if (
                cash_source
                and not attempted
                and len(options) == 1
                and len(baseline[0]["checks"]) == 1
                and first != cash_evidence.FIELD
                and cash_evidence.eligible(cash_source, filing, values, index)
            ):
                candidates = [first, cash_evidence.FIELD]
                scores, policy = learning.rank(candidates, statement=True)
                use_statement = scores and scores[cash_evidence.FIELD] > scores[first]
                chosen = cash_evidence.FIELD if use_statement else first
                if not learning.reserve(candidates, first, chosen, policy):
                    policy = {}
                elif use_statement:
                    return cash_evidence.recover(
                        client,
                        cik,
                        filing,
                        values,
                        index,
                        cash_source,
                        learning,
                        policy=policy,
                    )
            elif not learning.reserve(options, first, tasks[0]["field"], policy):
                tasks, policy = baseline, {}
        field = tasks[0]["field"]
        tag = options[field]
        url = f"{SEC_BASE}/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json"
        action = {**tasks[0], "concept": tag, "url": url, "status": "UNAVAILABLE"}
        if policy:
            action["policy"] = policy
        attempted.append(action)
        start_time = time.monotonic()
        try:
            data = client.get_json(url)
            if (
                client._normalize_cik(data["cik"]) != cik
                or data["taxonomy"] != "us-gaap"
                or data["tag"] != tag
            ):
                continue
            facts = list(_period_facts({tag: data}, cik, filing, period))
            if len(facts) != 1:
                continue
            v, amounts = facts[0]
            if v.line_item != field or v.restated or len(amounts) != 1:
                continue
            key = ("us-gaap:" + tag, "USD", v.period_start, period)
            match = reconcile(index.get(key, ()), amounts)
            if not match or not match[1] or match[0] != Decimal(str(v.value)):
                action["status"] = "MISMATCH"
                continue
            values.append((v, amounts))
            action.update(status="VERIFIED", context=match[1], amount=v.value)
        except (
            OSError,
            RuntimeError,
            AttributeError,
            TypeError,
            ValueError,
            KeyError,
            ArithmeticError,
        ):
            # Respect upstream backoff. The screen retains unresolved inputs.
            break
        finally:
            if learning:
                learning.costs[field] = min(
                    60000, round(1000 * (time.monotonic() - start_time))
                )
    return attempted


def annual(
    client: SecClient,
    query,
    year=None,
    accession=None,
    *,
    progress=lambda _: None,
    learning=None,
):
    cik = resolve(client, query)
    sub = client.submissions(cik)
    if client._normalize_cik(sub["cik"]) != cik:
        raise SelectionError("SEC issuer identifiers disagree.")
    recent = sub["filings"]["recent"]
    filings = {}
    periods = {}
    amendments = []
    if accession:
        if accession not in recent["accessionNumber"]:
            raise SelectionError("No matching accession in recent filings.")
        selected_index = recent["accessionNumber"].index(accession)
        if recent["form"][selected_index] not in ("10-K", "10-K/A"):
            raise SelectionError("The selected accession is not an annual filing.")
        try:
            selected = date.fromisoformat(recent["reportDate"][selected_index]).year
        except (ValueError, TypeError, IndexError) as exc:
            raise SelectionError("No valid annual report date.") from exc
        if year and selected != year:
            raise SelectionError("Accession and period disagree.")
        year = selected
    for i, form in enumerate(recent["form"]):
        if form not in ("10-K", "10-K/A"):
            continue
        try:
            end = date.fromisoformat(recent["reportDate"][i])
            filed = date.fromisoformat(recent["filingDate"][i])
        except (ValueError, TypeError, IndexError) as exc:
            raise SelectionError("Invalid SEC annual filing dates.") from exc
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
        if form == "10-K" and (end.year not in periods or filed > periods[end.year][0]):
            periods[end.year] = (filed, end)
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
    raw = client.companyfacts(cik)
    if client._normalize_cik(raw["cik"]) != cik:
        raise SelectionError("SEC issuer identifiers disagree.")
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
    if accession and filing["accession"] != accession:
        raise SelectionError("Requested accession superseded by an amended annual filing.")
    pages = {}
    index = {}
    digest = None
    try:
        html = client.get_bytes(filing["url"])
        digest = hashlib.sha256(html).hexdigest()
        index = inline_index(html, cik)
        parser = FilingText()
        parser.feed(html.decode("utf-8", "replace"))
        body = " ".join(" ".join(parser.parts).split())
        pages = {
            i + 1: body[j : j + 6000] for i, j in enumerate(range(0, len(body), 6000))
        }
    except (OSError, RuntimeError, ValueError):
        pass
    prior = filings.get(fy - 1)
    if (
        prior
        and not 350
        <= (
            date.fromisoformat(filing["period"]) - date.fromisoformat(prior["period"])
        ).days
        <= 378
    ):
        prior = None

    # A single vintage for prior-year numbers. Never mix comparative and standalone columns.
    values = list(_period_facts(gaap, cik, filing, filing["period"]))
    acquisition = recover_checks(
        client,
        cik,
        filing,
        values,
        index,
        int(sub.get("sic") or 0) in BANK_SICS,
        learning,
        cash_source=None if 6000 <= int(sub.get("sic") or 0) < 6800 else gaap,
    )
    if not acquisition and index and not 6000 <= int(sub.get("sic") or 0) < 6800:
        acquisition = cash_evidence.recover(
            client, cik, filing, values, index, gaap, learning
        )
    comparative = False
    original = {}
    prior_index = {}
    # Frequent issuers can fill SEC's recent submissions page in one year.
    # The current 10-K still contains a comparative balance sheet and income
    # statement. Anchor their end to the day before this fiscal year began.
    period = prior["period"] if prior else None
    if not period and index:
        income = next((v for v, _ in values if v.line_item == "net_income"), None)
        if income and income.period_start and not income.restated:
            end = date.fromisoformat(income.period_start) - timedelta(days=1)
            if (
                end.year == fy - 1
                and 350 <= (date.fromisoformat(filing["period"]) - end).days <= 378
            ):
                period = end.isoformat()
    if period:
        old = list(_period_facts(gaap, cik, prior, period)) if prior else []
        latest = list(_period_facts(gaap, cik, filing, period))
        comparative = {"total_assets", "net_income"} <= {v.line_item for v, _ in latest}
        if comparative and not prior:
            # Do not manufacture an older accession or admit an unverified
            # comparative anchor merely because Company Facts reports it.
            anchors = [
                v for v, _ in latest if v.line_item in {"total_assets", "net_income"}
            ]
            for v in [income, *anchors]:
                key = (f"{v.taxonomy}:{v.concept}", "USD", v.period_start, v.period_end)
                match = reconcile(index.get(key, ()), {Decimal(str(v.value))})
                if v.restated or not match or not match[1]:
                    comparative = False
                    break
            if comparative:
                prior = {**filing, "period": period, "comparative_only": True}
        if comparative:
            original = {v.line_item: v.value for v, _ in old if not v.restated}
            values += latest
        elif old:
            values += old
            try:
                raw_prior = client.get_bytes(prior["url"])
                prior["html_sha256"] = hashlib.sha256(raw_prior).hexdigest()
                prior_index = inline_index(raw_prior, cik)
            except (OSError, RuntimeError, ValueError):
                pass  # Standalone amounts remain located, never verified.
    reported = defaultdict(dict)
    figures = defaultdict(dict)
    refs = defaultdict(list)
    conflicts, reconciled, changed = [], [], []
    blocked = defaultdict(set)
    facts = []
    for v, observations in values:
        source = filing if v.accession == filing["accession"] else prior
        concept = f"{v.taxonomy}:{v.concept}"
        document = index if source is filing else prior_index
        matches = document.get(
            (concept, v.original_unit, v.period_start, v.period_end), ()
        )
        result = reconcile(matches, observations)
        if result is None or (v.restated and len(observations) == 1):
            conflicts.append(f"{v.fiscal_year} {v.line_item}")
            blocked[v.fiscal_year].add(v.line_item)
            continue
        amount, context = result
        if v.restated or len({m[0] for m in matches}) > 1:
            reconciled.append(
                {
                    "item": v.line_item,
                    "period": v.period_end,
                    "amount": float(amount),
                    "observations": [[float(n), ref, d] for n, ref, d in matches],
                }
            )
            v = replace(
                v,
                value=float(amount),
                restated=False,
                source_text=f"{concept}={amount:f} {v.original_unit}",
            )
        if v.fiscal_year == fy - 1 and original.get(v.line_item, v.value) != v.value:
            changed.append(v.line_item)
        reported[v.fiscal_year][v.line_item] = v
        figures[v.fiscal_year][v.line_item] = v.value
        facts.append(
            {
                "item": v.line_item,
                "amount": v.value,
                "concept": concept,
                "context": context,
                "start": v.period_start,
                "end": v.period_end,
                "unit": v.original_unit,
                "accession": v.accession,
                "url": source["url"],
            }
        )
        refs[v.line_item].append(
            Evidence(
                source["url"],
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
        # All inputs have been bound to this report, period and USD unit.
        mismatch = debt_mismatch(reported[y])
        if mismatch:
            conflicts.append(f"{y} total_debt")
        for key, parents in debt_derivations(amounts, blocked[y]).items():
            if key == "total_debt" and mismatch:
                continue
            if len(parents) == 2:
                derive(key, *parents)
            else:
                parent = parents[0]
                amounts[key] = amounts[parent]
                refs[key].extend(e for e in refs[parent] if e.fiscal_year == y)
                derivations.append(f"{y} {key} = {parent}")
    if not figures[fy]:
        raise SelectionError("No compatible USD facts in the selected annual filing.")
    sic = int(sub.get("sic") or 0)
    meta = {
        "source": "SEC",
        "balance_proof": COMPONENT_PROOF
        if "long_term_debt" in figures[fy] and not getattr(learning, "suspended", False)
        else BALANCE_PROOF,
        "cik": cik,
        **filing,
        "available_periods": [
            str(periods[y][1]) for y in sorted(periods, reverse=True)
        ],
        "ticker": next(iter(sub.get("tickers") or []), None),
        "conflicting_facts": conflicts,
        "reconciled": reconciled,
        "previous": prior,
        "entity_type": "bank"
        if sic in BANK_SICS
        else "financial_institution"
        if 6000 <= sic < 6800
        else "industrial"
        if 2000 <= sic < 4000
        else "non_manufacturer",
        "sic": sic,
        "facts": facts,
        "derivations": derivations,
        "comparative_columns": comparative,
        "changed_comparatives": changed,
        "amendments": [a for a in amendments if a["period"] == filing["period"]],
        "html_sha256": digest,
        "text_unavailable": not pages,
        "text_locator": "HTML text blocks of 6000 characters, not PDF pages",
    }
    if (
        "inventory" not in figures[fy]
        and {"cash", "accounts_receivable"} <= figures[fy].keys()
        and not getattr(learning, "suspended", False)
        and not 6000 <= sic < 6800
    ):
        meta["liquidity_proof"] = LIQUIDITY_PROOF
    if acquisition:
        meta["acquisition"] = acquisition
        conflicts.extend(
            f"{fy} {a['field']}" for a in acquisition if a["status"] == "MISMATCH"
        )
    return sub["name"], fy, figures[fy], figures.get(fy - 1), dict(refs), meta, pages
