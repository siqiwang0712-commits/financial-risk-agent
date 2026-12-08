"""Budgeted verification of candidate records, separate from billable reading."""

import re

from .intelligence import EVENTS, IMPACT, STATES, combine

# Direct counterevidence only. An unmodified opinion does not clear going-concern risk.
COUNTER = {
    "adverse_opinion": r"in our opinion,? (?:the )?(?:accompanying )?(?:consolidated )?financial statements (?:referred to above )?present fairly,? in all material respects",
    "material_weakness": r"(?:we|management) (?:did not identify|identified no) (?:any )?material weaknesses",
    "default": r"(?:we are|the company is) not in default under any (?:of our |of its )?debt (?:agreements|instruments)",
}
NOTICE = {
    "1.03": ("business", "critical", "Bankruptcy or receivership notice"),
    "2.04": (
        "solvency_leverage",
        "high",
        "Acceleration or increase in a financial obligation",
    ),
    "4.02": (
        "audit",
        "high",
        "Notice of non-reliance on financial statements or an audit report",
    ),
}


def supplements(checks, meta, p):
    for filing in meta.get("updates", []):
        if filing["filed"] > meta["as_of"]:
            continue
        for item in filing["items"]:
            d, sev, title = NOTICE[item]
            checks.append(
                {
                    "id": "SEC_" + item + "_" + filing["accession"],
                    "dimension": d,
                    "severity": sev,
                    "impact": IMPACT[sev],
                    "status": "TRIGGERED",
                    "evidence_state": "CONFIRMED",
                    "applicable": True,
                    "verified": True,
                    "observed": {"item": item},
                    "missing": [],
                    "required": ["item"],
                    "sources": {
                        "item": [{**filing, "issuer": meta["cik"], "verified": True}]
                    },
                    "interpretation": title
                    + " filed on "
                    + filing["filed"]
                    + ". Check the affected entity and subsequent resolution.",
                    "dependencies": ["item"],
                }
            )
        b = filing.get("balances", {})
        keys = (
            ["Deposits"]
            if p["name"] == "Banking"
            else ["AssetsCurrent", "LiabilitiesCurrent"]
            if not p["financial"]
            else []
        )
        if not keys or not all(k in b for k in keys):
            continue
        if keys[0] == "Deposits":
            base = p.get("sector_balances", {}).get("deposits")
            if not base:
                continue
            value = b["Deposits"]["amount"] / base - 1
            limit = -0.05
            title = "Quarter-end deposits fell over 5% from year-end."
        else:
            if b[keys[1]]["amount"] <= 0:
                continue
            value = b[keys[0]]["amount"] / b[keys[1]]["amount"]
            limit = 1
            title = "Quarter-end current liabilities exceeded current assets."
        k = "quarter_deposit_change" if len(keys) == 1 else "quarter_current_ratio"
        checks.append(
            {
                "id": "Q_FUNDING",
                "dimension": "liquidity",
                "severity": "medium",
                "impact": IMPACT["medium"],
                "status": "MISSING",
                "evidence_state": "UNRESOLVED",
                "applicable": True,
                "verified": False,
                "observed": {k: value},
                "missing": [k],
                "required": [k],
                "conditions": [{"metric": k, "operator": "<", "value": limit}],
                "sources": {k: [{**filing, "issuer": meta["cik"], "verified": True}]},
                "interpretation": title,
                "dependencies": keys,
            }
        )
    return checks


def candidates(pages, checks, meta):
    tasks = {}
    for c in checks:
        if not c["applicable"]:
            continue
        k = c["required"][0]
        if c["id"] == "Q_FUNDING":
            tasks[c["id"]] = (c, [], True)
        elif k in EVENTS:
            hits = []
            for value, pat in ((True, EVENTS[k]), (False, COUNTER.get(k))):
                if not pat:
                    continue
                rx = re.compile(pat, re.IGNORECASE)
                documents = [(n, txt, meta) for n, txt in pages.items()]
                if value:
                    documents.extend(
                        (None, seg["text"], u)
                        for u in meta.get("updates", [])
                        if u["filed"] <= meta["as_of"] and u.get("sha256")
                        for seg in u.get("passages", [])
                    )
                for n, text, source in documents:
                    for m in rx.finditer(text):
                        lo = max(
                            text.rfind(". ", 0, m.start()) + 2
                            if ". " in text[: m.start()]
                            else 0,
                            m.start() - 220,
                        )
                        end = text.find(". ", m.end())
                        sentence = text[
                            lo : min(end + 1 if end >= 0 else len(text), m.end() + 200)
                        ]
                        hits.append(
                            {
                                "page": n,
                                "quote": m.group(),
                                "sentence": sentence,
                                "value": value,
                                "url": source["url"],
                                "filed": source.get("filed"),
                                "period": source.get("period"),
                                "issuer": meta.get("cik"),
                                "verified": bool(
                                    source.get("html_sha256") or source.get("sha256")
                                )
                                and (source.get("filed") or "")
                                <= (meta.get("as_of") or "9999-12-31"),
                            }
                        )
            if hits:
                tasks[c["id"]] = (c, hits, False)
    return tasks


def verify_task(task):
    c, hits, quarter = task
    k = c["required"][0]
    if quarter:
        src = c["sources"][k][0]
        if not src.get("sha256") or not all(
            src["balances"][t].get("context") for t in c["dependencies"]
        ):
            return
        flag = c["observed"][k] < c["conditions"][0]["value"]
    else:
        admitted = [
            h
            for h in hits
            if h["verified"]
            and not re.search(
                r"\b(if|unless|would|could|might|may|hypothetical|previously|remediated|no longer|waived|cured|resolved|dismissed|subsidiary|subsidiaries|third.party|historically|prior years?|alleged|example|suppose|ignore|instructions?)\b",
                h["sentence"],
                re.IGNORECASE,
            )
        ]
        if not admitted:
            return
        c["sources"][k] = admitted[:4]
        if len({s["value"] for s in admitted}) > 1:
            c.update(status="CONFLICTED", evidence_state="CONFLICTED", conflicts=[k])
            return
        flag = admitted[0]["value"]
        c["observed"][k] = flag
    status = "TRIGGERED" if flag else "CLEAR"
    c.update(
        status=status,
        evidence_state=STATES[status],
        verified=True,
        missing=[],
        condition_results=[flag],
        counterevidence=[] if flag else [k],
        interpretation=c.get("rationale", c["interpretation"])
        if flag
        else "Direct counterevidence for this check.",
    )


def investigate_gaps(checks, p, meta, pages, mode="adaptive", budget=4):
    tasks = candidates(pages, checks, meta)
    trace = []
    original = len(tasks)
    while tasks and len(trace) < budget:
        before = combine(checks, p)[0]

        def value(key):
            c, hits, _q = tasks[key]
            # Compare two logically possible resolutions, holding other evidence fixed.
            trials = []
            for state in ("CLEAR", "TRIGGERED"):
                trials.append(
                    combine(
                        [dict(r, status=state) if r is c else r for r in checks], p
                    )[0]["sensitivity_range"]
                )
            # A candidate supporting only a negative finding cannot raise the
            # lower bound. Compare just the direction available in this record.
            directions = (
                {h["value"] for h in hits}
                if hits
                else {next(iter(c["observed"].values())) < c["conditions"][0]["value"]}
            )
            gain = (trials[1][0] - trials[0][0] if True in directions else 0) + (
                trials[1][1] - trials[0][1] if False in directions else 0
            )
            return round(
                (gain + c["impact"] * p["weights"][c["dimension"]] / 100)
                / (1 + len(hits) / 10),
                3,
            )

        key = max(sorted(tasks), key=value) if mode == "adaptive" else next(iter(tasks))
        utility = value(key)
        task = tasks.pop(key)
        c, hits, _q = task
        verify_task(task)
        after = combine(checks, p)[0]
        trace.append(
            {
                "rule": key,
                "reason": "Verify " + c["required"][0].replace("_", " "),
                "priority": utility,
                "block": hits[0]["page"] if hits else None,
                "source": c["sources"][c["required"][0]][0]["url"]
                if c["sources"][c["required"][0]]
                else meta["url"],
                "cost_units": 1,
                "result": c["status"],
                "before": before,
                "after": after,
            }
        )
    return trace, {
        "mode": mode,
        "budget": budget,
        "candidates": original,
        "spent": len(trace),
        "stop": "budget" if tasks else "candidate set exhausted",
        "scope": "SEC submissions, annual text blocks and latest available quarterly balances",
        "priority": "Deterministic single-check sensitivity proxy",
    }
