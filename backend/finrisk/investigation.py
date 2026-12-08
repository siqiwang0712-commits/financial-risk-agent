"""Bounded research on already retrieved SEC blocks. No model-selected network targets."""

import hashlib
import json
import re

from .intelligence import ACTIONS, combine, evaluate, scenarios
from .metrics import calculate_metrics

SEARCH = {
    "liquidity": r"credit facilit|available borrowing|commercial paper|liquidity and capital resources",
    "cash_flow": r"working capital|changes in (?:accounts receivable|inventories)|operating activities",
    "profitability": r"gross margin|operating income (?:increased|decreased)|pricing pressure",
    "solvency_leverage": r"debt maturities|covenant|refinanc|in default under",
    "earnings_quality": r"allowance for credit losses|revenue recognition|inventory valuation",
    "business": r"substantial doubt|chapter 11|risk factors",
    "governance": r"material weakness|internal control over financial reporting",
    "audit": r"critical audit matters|opinion on the financial statements|restatement",
}


def investigate(pages, checks, profile, budget=4):
    selected = {}
    trace = []
    quotes = []
    pending = set(SEARCH)
    boost = {}
    while pending and len(selected) < budget:

        def utility(d):
            group = [c for c in checks if c["dimension"] == d and c["applicable"]]
            benefit = max(
                (
                    c["impact"]
                    * (
                        2
                        if c["status"] == "TRIGGERED"
                        else 1
                        if c["status"] == "CONFLICTED"
                        else 0.5
                        if c["status"] == "MISSING"
                        else 0.1
                    )
                    for c in group
                ),
                default=0,
            )
            return boost.get(d, 1) * benefit * profile["weights"][d] / 6

        d = max(sorted(pending), key=utility)
        pending.remove(d)
        if utility(d) == 0:
            continue
        best = None
        for n, text in pages.items():
            if n in selected:
                continue
            for match in re.finditer(SEARCH[d], text, re.IGNORECASE):
                start = match.start()
                area = text[max(0, start - 180) : start + 800]
                strength = len(
                    re.findall(
                        r"million|billion|due to|increased|declined|decreased|because|maturities",
                        area,
                        re.IGNORECASE,
                    )
                )
                candidate = (strength, n, start)
                if best is None or candidate > best:
                    best = candidate
        trace.append(
            {
                "dimension": d,
                "priority": round(utility(d), 2),
                "block": best[1] if best else None,
                "result": "retrieved" if best else "no new passage",
                "reason": ACTIONS[d],
            }
        )
        if best:
            _, n, start = best
            block = pages[n]
            selected[n] = block
            left = block.rfind(". ", max(0, start - 180), start)
            right = block.find(". ", start + 60, start + 520)
            quotes.append(
                {
                    "topic": d.replace("_", " ").title(),
                    "page": n,
                    "text": block[
                        left + 2 if left >= 0 else start : right + 1
                        if right > 0
                        else start + 360
                    ],
                }
            )
            # Reinvestigate cash conversion when management attributes changes to collections.
            if (
                d == "cash_flow"
                and re.search(
                    "receivables|inventory", quotes[-1]["text"], re.IGNORECASE
                )
                and "earnings_quality" in pending
            ):
                boost["earnings_quality"] = 3
    return selected, quotes, trace


def digest(payload):
    return hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
    ).hexdigest()


def seal(record):
    old = record.pop("certificate")
    payload = json.loads(json.dumps(record, allow_nan=False))
    cert = {
        "schema_version": "0.6.0",
        "workflow": old,
        "bundle_id": old["bundle_id"],
        "created_at": old["created_at"],
        "policy_version": old["policy_version"],
        "calibration_status": old["calibration_status"],
        "agent_trace": old.get("agent_trace"),
        "record_hash": digest(payload),
    }
    cert["certificate_hash"] = digest(cert)
    return {**payload, "certificate": cert}


def check_record(record):
    c = record["certificate"]
    return (
        c["schema_version"] == "0.6.0"
        and digest({k: v for k, v in c.items() if k != "certificate_hash"})
        == c["certificate_hash"]
        and digest({k: v for k, v in record.items() if k != "certificate"})
        == c["record_hash"]
        and c["bundle_id"] == record["id"] == c["workflow"]["bundle_id"]
    )


TREND = {
    "liquidity": "current_ratio",
    "solvency_leverage": "debt_to_assets",
    "profitability": "operating_margin",
    "cash_flow": "operating_cash_flow",
    "earnings_quality": "cfo_to_net_income",
}


def describe(c):
    def display(k, v):
        label = k.replace("_", " ")
        if isinstance(v, bool) or not isinstance(v, (float, int)):
            return ""
        if k in (
            "cash",
            "net_income",
            "free_cash_flow",
            "operating_cash_flow",
            "working_capital",
            "shareholder_equity",
        ):
            return f"{label} USD {v / 1e6:,.1f}m"
        if k.endswith(("_change", "_growth", "_margin", "_return")):
            return f"{label} {v:.2%}"
        return f"{label} {v:,.3g}"

    figures = ", ".join(
        filter(
            None,
            [
                display(k, v)
                for k, v in c["observed"].items()
                if v is not None and k not in c.get("conflicts", [])
            ],
        )
    )
    return (
        c["interpretation"].rstrip(".")
        + "."
        + (" Observed " + figures + "." if figures else "")
    )


def priorities(checks, active, p, f):
    rows = []
    history = f.get("previous") or {}
    fields = (
        ["deposits", "net_interest", "shareholder_equity"]
        if p["name"] == "Banking"
        else ["premiums", "claims", "investment_income"]
        if p["financial"]
        else [
            "operating_cash_flow",
            "net_income",
            "cash",
            "revenue",
            "shareholder_equity",
        ]
    )
    facts = {
        (v["item"], v["end"]): v
        for v in f["facts"] + f.get("sector_facts", [])
        if v["verified"]
    }
    targets = {
        "liquidity": "cash",
        "profitability": "net_income",
        "solvency_leverage": "shareholder_equity",
        "cash_flow": "operating_cash_flow",
        "earnings_quality": "net_income",
    }
    for c in [
        *active,
        *[
            v
            for v in checks
            if v["status"] in {"CONFLICTED", "STALE", "MISSING"}
            and v["severity"] == "critical"
        ],
    ]:
        d = c["dimension"]
        if any(r["dimension"] == d for r in rows):
            continue
        keys = (
            [targets.get(d)]
            if not p["financial"]
            else [fields[len(rows) % len(fields)]]
        )
        keys += [k for k in fields if k not in keys]
        k = next(
            (
                key
                for key in keys
                if (key, f["period"]) in facts and (key, history.get("period")) in facts
            ),
            None,
        )
        curr = facts.get((k, f["period"]))
        prev = facts.get((k, history.get("period")))
        comparison = (
            f"{k.replace('_', ' ').capitalize()} moved from USD {prev['amount'] / 1e6:,.1f}m to {curr['amount'] / 1e6:,.1f}m. "
            if curr and prev
            else ""
        )
        issue = (
            describe(c)
            if c["status"] == "TRIGGERED"
            else "Unresolved " + c["required"][0].replace("_", " ") + "."
        )
        task = ACTIONS[d]
        if p["financial"] and d in {
            "solvency_leverage",
            "liquidity",
            "business",
            "earnings_quality",
        }:
            task = (
                "Reconcile "
                + p["focus"]
                + " with the latest regulatory filing and identify available buffers."
            )
        if c["id"].startswith("SEC_"):
            task = "Read the notice, verify the affected entity and check for a later resolution."
        rows.append(
            {
                "dimension": d,
                "priority": len(rows) + 1,
                "title": d.replace("_", " ").title(),
                "issue": issue,
                "observed": c["observed"],
                "comparison": comparison,
                "investigation": task,
                "rule": c["id"],
                "source": curr["url"] if curr else f["url"],
                "relevance": "Can set the critical floor"
                if c["severity"] == "critical" and c["id"] != "SOL_008"
                else "Recheck this dimension after the next filing.",
                "text": issue + " " + comparison + task,
            }
        )
        if len(rows) == 5:
            break
    return rows


def transmission(shock):
    n = shock["name"]
    if n == "Revenue stress":
        return "See the fixed-cost case for the effect on operating earnings."
    if n == "Repricing cost":
        return "Additional annual interest before any hedging or tax effects."
    if n == "Refinancing gap":
        return "Funding required before operating inflows or unused facilities."
    target = (
        "cash after investment"
        if n in {"Cash after investment", "Capital spending shock"}
        else "cash buffer"
        if n in {"Deposit runoff", "Liquidity shock", "Working capital"}
        else "income"
    )
    return (
        ("Negative " if shock["usd"] < 0 else "Nonnegative ")
        + target
        + " under this assumption."
    )


def complete(record, checks, p, trace):
    a = record["assessment"]
    f = record["filing"]
    x = record["inputs"]["current"]
    prior = record["inputs"]["previous"] or {}
    risk, dims, quality, active = combine(checks, p)
    old = calculate_metrics(prior, record["inputs"]["year"] - 1)
    votes = []
    for dim in dims:
        key = TREND.get(dim["name"])
        trend = "UNCLEAR"
        if key and dim["executed"]:
            now = a["metrics"][key]["value"] if key in a["metrics"] else x.get(key)
            past = old[key].value if key in old else prior.get(key)
            if now is not None and past is not None:
                delta = (now - past) * (-1 if key == "debt_to_assets" else 1)
                vote = 0 if abs(delta) <= 0.02 * abs(past) else 1 if delta > 0 else -1
                votes.append(vote)
                trend = {0: "STABLE", 1: "IMPROVING", -1: "DETERIORATING"}[vote]
        dim.update(trend=trend, indicator=key)
    risk["outlook"] = (
        "UNCLEAR"
        if len(votes) < 2
        else "IMPROVING"
        if sum(votes) > 1
        else "DETERIORATING"
        if sum(votes) < -1
        else "STABLE"
    )
    mitigants = []
    for key, text in (
        ("free_cash_flow", "Operating cash flow covered reported capital spending."),
        ("working_capital", "Current assets exceeded current liabilities."),
        ("operating_margin", "Operations generated a positive margin."),
    ):
        metric = a["metrics"][key]
        if (
            not p["financial"]
            and (metric["value"] or 0) > 0
            and metric["source_refs"]
            and all(e["verified"] for e in metric["source_refs"])
        ):
            mitigants.append(text)
    if 1 in votes and -1 in votes:
        risk["outlook"] = "MIXED"
    sector = p.get("sector_metrics", {})
    if p["financial"]:
        direction = [
            v
            for k, v in sector.items()
            if k
            in {
                "earnings_change",
                "book_capital_change",
                "premium_change",
                "deposit_change",
                "spread_income_change",
                "investment_change",
            }
            and v is not None
        ]
        pos, neg = any(v > 0.02 for v in direction), any(v < -0.02 for v in direction)
        risk["outlook"] = (
            "UNCLEAR"
            if len(direction) < 2
            else "MIXED"
            if pos and neg
            else "IMPROVING"
            if pos
            else "DETERIORATING"
            if neg
            else "STABLE"
        )
        for k in [
            "deposit_change",
            "premium_change",
            "book_capital_change",
            "spread_income_change",
        ]:
            if sector.get(k) is not None and sector[k] > 0:
                mitigants.append(
                    {
                        "deposit_change": "Deposits",
                        "premium_change": "Earned premiums",
                        "book_capital_change": "Book equity",
                        "spread_income_change": "Net interest income",
                    }[k]
                    + f" rose {sector[k]:.1%} over the year."
                )
    recommendations = priorities(checks, active, p, f)
    actions = [r["text"] for r in recommendations]
    drivers = [describe(c) for c in active]
    shocks = scenarios(x, p)
    for shock in shocks:
        shock["source"] = f.get("statement_url", f["url"])
        shock["interpretation"] = transmission(shock)
    summary = " ".join(
        [
            (
                risk["rating"].replace("_", " ").title()
                + " observed risk. Outlook is "
                + risk["outlook"].lower()
                + "."
                if risk["score"] is not None
                else "Evidence supports only a limited assessment."
            ),
            *(drivers[:2] or ["No verified threshold breach in completed checks."]),
            *mitigants[:1],
            *(r["investigation"] for r in recommendations[:1]),
        ]
    )
    gaps = [
        c["id"] for c in checks if c["status"] in ("MISSING", "CONFLICTED", "STALE")
    ]
    auth = a["assurance"]
    record.update(
        schema_version="0.6.0",
        company={"name": a["company"], "cik": f["cik"]},
        assessment_date=record["certificate"]["created_at"],
        assessment_status="PARTIAL"
        if gaps or risk["score"] is None or f["narrative"] != "excerpts reviewed"
        else "COMPLETE",
        risk_assessment=risk,
        assessment_confidence={
            "stability": "UNDETERMINED"
            if risk["score"] is None
            else "STABLE"
            if risk["stable"]
            else "PROVISIONAL",
            "as_of": f.get("as_of"),
            "critical_gaps": [
                c["required"][0]
                for c in checks
                if c["id"] in gaps and c["severity"] == "critical"
            ],
            "meaning": "Strict check sensitivity, without a probability guarantee.",
        },
        recommendations=recommendations,
        risk_dimensions=dims,
        executive_summary=summary,
        checks=checks,
        financial_metrics={k: v["value"] for k, v in a["metrics"].items()},
        historical_performance=f["history"],
        key_risk_drivers=drivers,
        mitigating_factors=mitigants,
        industry_analysis=p,
        scenario_analysis=shocks,
        recommended_actions=actions[:5],
        evidence={
            "coverage": quality,
            "verified_sources": [i for i, v in enumerate(f["facts"]) if v["verified"]],
            "unresolved_items": gaps,
        },
        assurance={
            "automation_allowed": auth["automation_allowed"],
            "calibration_status": auth["calibration_status"],
            "authorization": "ALLOWED"
            if auth["automation_allowed"]
            else "HUMAN_APPROVAL_REQUIRED"
            if a["final_decision"] == "REVIEW"
            else "NOT_AUTHORIZED",
        },
        investigation=trace,
    )
    return seal(record)


def plan(agent, current, prior, year, meta, pages, refs, active=True, **kwargs):
    checks, p = evaluate(
        agent.pipeline.rules.rules,
        current,
        prior,
        year,
        meta,
        pages if active else {},
        refs,
        budget=4 if active else 0,
        **kwargs,
    )
    selected, quotes, trace = investigate(pages, checks, p, 4 if active else 0)
    return checks, p, selected, quotes, p.pop("steps") + trace
