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
    actions = list(dict.fromkeys(ACTIONS[c["dimension"]] for c in active))
    if p["financial"]:
        actions.insert(
            0,
            "Obtain sector-specific measures of "
            + p["focus"]
            + " before assigning a consolidated rating.",
        )
    for d in sorted(dims, key=lambda d: d["bounds"][1] - d["bounds"][0], reverse=True):
        if d["unresolved"] and ACTIONS[d["name"]] not in actions:
            actions.append(ACTIONS[d["name"]])
    drivers = [c["id"] + " · " + c["interpretation"] for c in active]
    summary = " ".join(
        [
            (
                risk["rating"].replace("_", " ").title() + " observed risk."
                if risk["score"] is not None
                else "Evidence supports only a limited assessment."
            ),
            *(drivers[:2] or ["No verified threshold breach in completed checks."]),
            *mitigants[:1],
            *actions[:1],
        ]
    )
    gaps = [c["id"] for c in checks if c["status"] in ("MISSING", "CONFLICTED")]
    auth = a["assurance"]
    record.update(
        schema_version="0.6.0",
        company={"name": a["company"], "cik": f["cik"]},
        assessment_date=record["certificate"]["created_at"],
        assessment_status="PARTIAL"
        if gaps or risk["score"] is None or f["narrative"] != "excerpts reviewed"
        else "COMPLETE",
        risk_assessment=risk,
        risk_dimensions=dims,
        executive_summary=summary,
        checks=checks,
        financial_metrics={k: v["value"] for k, v in a["metrics"].items()},
        historical_performance=f["history"],
        key_risk_drivers=drivers,
        mitigating_factors=mitigants,
        industry_analysis=p,
        scenario_analysis=scenarios(x, p),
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
        **kwargs,
    )
    selected, quotes, trace = investigate(pages, checks, p, 4 if active else 0)
    return checks, p, selected, quotes, trace
