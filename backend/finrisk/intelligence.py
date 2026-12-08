"""Observed annual risk, separate from authority to act on the assessment."""

from .facts import build_facts
from .metrics import calculate_metrics
from .rules import OPS
from .sector import sector_inputs

POLICY = "annual-screen/0.6.0-r2"
STATES = {
    "CLEAR": "CLEARED",
    "TRIGGERED": "CONFIRMED",
    "MISSING": "UNRESOLVED",
    "CONFLICTED": "CONFLICTED",
    "NOT_APPLICABLE": "NOT_APPLICABLE",
    "STALE": "STALE",
}


def logic(operator, values):
    if not values:
        raise ValueError("Empty rule")
    if operator == "NOT" and len(values) == 1:
        return None if values[0] is None else not values[0]
    if operator not in ("AND", "OR"):
        raise ValueError("Invalid connective")
    decisive = operator == "OR"
    return decisive if decisive in values else None if None in values else not decisive


def expression(node, leaves):
    if isinstance(node, int):
        return leaves[node]
    return logic(node["op"], [expression(child, leaves) for child in node["args"]])


DIMENSIONS = (
    "liquidity",
    "solvency_leverage",
    "profitability",
    "cash_flow",
    "earnings_quality",
    "business",
    "governance",
    "audit",
)
LABELS = ("VERY_LOW", "LOW", "MODERATE", "HIGH", "CRITICAL")
IMPACT = {"medium": 38, "high": 65, "critical": 85}
# Inclusive SIC ranges, first match wins. Weights are design choices, never peer statistics.
PROFILES = [
    (6020, 6299, "Banking"),
    (6300, 6499, "Insurance"),
    (6500, 6799, "Real estate / REIT"),
    (7370, 7379, "Software"),
    (3570, 3579, "Technology"),
    (3670, 3679, "Technology"),
    (2830, 2839, "Healthcare"),
    (8000, 8099, "Healthcare"),
    (1300, 1399, "Energy"),
    (2900, 2999, "Energy"),
    (4800, 4899, "Telecommunications"),
    (4900, 4999, "Utilities"),
    (4000, 4799, "Transportation"),
    (5200, 5999, "Retail"),
    (2000, 2199, "Consumer goods"),
    (2200, 3999, "Manufacturing"),
    (6000, 6999, "Financial services"),
]
FOCUS = {
    "Retail": "inventory and supplier terms",
    "Banking": "regulatory capital and deposit funding",
    "Insurance": "reserve adequacy and capital",
    "Real estate / REIT": "refinancing and funds from operations",
    "Software": "renewals and deferred revenue",
    "Energy": "commodity exposure and spending commitments",
    "Utilities": "regulated returns and borrowing costs",
    "Technology": "customer concentration and inventory",
    "Manufacturing": "capacity use and working capital",
    "Consumer goods": "input costs and pricing",
    "Transportation": "fuel and fleet commitments",
    "Healthcare": "reimbursement and product concentration",
    "Telecommunications": "network investment and maturities",
}
DEPS = {
    "current_ratio": "current_assets current_liabilities",
    "working_capital": "current_assets current_liabilities",
    "quick_ratio": "current_assets current_liabilities inventory",
    "cash_ratio": "cash current_liabilities",
    "debt_to_equity": "total_debt shareholder_equity",
    "debt_to_assets": "total_debt total_assets",
    "liabilities_to_assets": "total_liabilities total_assets",
    "debt_to_ebitda": "total_debt ebitda",
    "negative_ebitda_leverage": "total_debt ebitda",
    "net_margin": "net_income revenue",
    "gross_margin": "gross_profit revenue",
    "operating_margin": "operating_income revenue",
    "roa": "net_income total_assets",
    "free_cash_flow": "operating_cash_flow capital_expenditure",
    "fcf_margin": "operating_cash_flow capital_expenditure revenue",
    "cfo_to_net_income": "operating_cash_flow net_income",
    "receivable_days": "accounts_receivable revenue",
    "inventory_days": "inventory revenue gross_profit",
    "cash_conversion_cycle": "accounts_receivable inventory accounts_payable revenue gross_profit",
}
ACTIONS = {
    "liquidity": "Reconcile the next 12 months of maturities with unrestricted cash and committed facilities.",
    "solvency_leverage": "Check debt repricing dates, covenant headroom and the next refinancing need.",
    "profitability": "Reconcile operating margin changes with pricing, volume and input costs.",
    "cash_flow": "Bridge operating cash flow to receivables, inventory, payables and capital spending.",
    "earnings_quality": "Reconcile reported earnings with collections and noncash adjustments.",
    "business": "Check going-concern language and management’s funding plan in the original filing.",
    "governance": "Verify remediation milestones against the latest controls assessment.",
    "audit": "Read the signed auditor opinion and any subsequent restatement notice.",
}
EVENTS = {
    "going_concern_doubt": r"(?:these conditions(?: and events)?|these matters|these factors|these events) (?:raise|cast) substantial doubt (?:about|on) (?:our|the company.s) ability to continue as a going concern",
    "material_weakness": r"(?:we|management) (?:have |has )?identified (?:a|one or more) material weakness",
    "adverse_opinion": r"in our opinion,? .{1,100}?financial statements (?:referred to above )?do not present fairly",
    "bankruptcy": r"(?:we|the company) (?:have |has )?filed (?:a |voluntary |voluntary petitions? |petitions? )+for (?:relief|reorganization) under chapter (?:7|11)",
    "default": r"(?:we are|the company is) (?:currently )?in default (?:under|on) (?:our|its|the) (?:credit|loan|debt|senior)",
    "refinancing_dependency": r"(?:we are|the company is) dependent on refinancing",
}
EXTRA = [
    ("AUD_OP", "audit", "adverse_opinion"),
    ("BUS_BANKRUPTCY", "business", "bankruptcy"),
    ("SOL_DEFAULT", "solvency_leverage", "default"),
]


def rating(score):
    return "UNDETERMINED" if score is None else LABELS[min(4, int(score // 20))]


def profile(sic):
    name = next((n for lo, hi, n in PROFILES if lo <= sic <= hi), "General")
    financial = name in ("Banking", "Insurance", "Financial services")
    weights = dict(zip(DIMENSIONS, [18, 19, 14, 17, 12, 9, 5, 6], strict=True))
    if financial:
        weights.update(
            liquidity=0, solvency_leverage=12, cash_flow=0, earnings_quality=0
        )
    if name == "Retail":
        weights.update(liquidity=12, cash_flow=22, earnings_quality=17)
    if name in ("Real estate / REIT", "Utilities", "Telecommunications"):
        weights.update(solvency_leverage=27, profitability=7)
    if name in ("Banking", "Insurance"):
        weights.update(earnings_quality=14, liquidity=20 if name == "Banking" else 0)
    return {
        "name": name,
        "weights": weights,
        "focus": FOCUS.get(name, "funding and operating resilience"),
        "benchmark": "Generic screening thresholds. No peer percentiles.",
        "financial": financial,
    }


def scenarios(x, p):
    x = {**x, **p.get("sector_balances", {})}
    tests = [
        ("Revenue stress", "revenue × 0.90", ["revenue"], lambda a: a * 0.9),
        (
            "Margin compression",
            "operating income − 2% of revenue",
            ["operating_income", "revenue"],
            lambda a, b: a - 0.02 * b,
        ),
        (
            "Repricing cost",
            "total debt × 2% if all debt reprices",
            ["total_debt"],
            lambda a: a * 0.02,
        ),
        (
            "Refinancing gap",
            "current maturities − cash, floored at zero",
            ["current_maturities", "cash"],
            lambda a, b: max(a - b, 0),
        ),
        (
            "Cash after investment",
            "OCF − 20% of |OCF| − |capex|",
            ["operating_cash_flow", "capital_expenditure"],
            lambda a, b: a - abs(a) * 0.2 - abs(b),
        ),
        (
            "Working capital",
            "90% of current assets − current liabilities",
            ["current_assets", "current_liabilities"],
            lambda a, b: a * 0.9 - b,
        ),
    ]
    tests.extend(
        [
            (
                "Fixed-cost demand shock",
                "operating profit − 10% of revenue, no cost cuts",
                ["operating_income", "revenue"],
                lambda a, b: a - 0.1 * b,
            ),
            (
                "Capital spending shock",
                "OCF − 115% of absolute capex",
                ["operating_cash_flow", "capital_expenditure"],
                lambda a, b: a - 1.15 * abs(b),
            ),
            (
                "Liquidity shock",
                "80% of cash − current maturities",
                ["cash", "current_maturities"],
                lambda a, b: 0.8 * a - b,
            ),
        ]
    )
    if p["financial"]:
        tests = (
            [
                (
                    "Deposit runoff",
                    "cash − 10% of deposits, no replacement funding",
                    ["cash", "deposits"],
                    lambda a, b: a - 0.1 * b,
                ),
                (
                    "Deposit repricing",
                    "net interest income − 1% of closing deposits",
                    ["net_interest", "deposits"],
                    lambda a, b: a - 0.01 * b,
                ),
            ]
            if p["name"] == "Banking"
            else [
                (
                    "Claims shock",
                    "pretax income − 10% of claims, no recoveries",
                    ["pretax_income", "claims"],
                    lambda a, b: a - 0.1 * b,
                ),
                (
                    "Investment shock",
                    "pretax income − 15% of investment income",
                    ["pretax_income", "investment_income"],
                    lambda a, b: a - 0.15 * b,
                ),
            ]
        )
    return [
        {
            "name": n,
            "formula": f,
            "inputs": {k: x[k] for k in keys},
            "usd": round(fn(*(x[k] for k in keys)), 2),
        }
        for n, f, keys, fn in tests
        if all(x.get(k) is not None for k in keys)
    ]


def evaluate(
    rules,
    x,
    prior,
    y,
    meta,
    pages,
    refs,
    *,
    generic=False,
    trust_unverified=False,
    mode="adaptive",
    budget=4,
):
    p = profile(0 if generic else meta.get("sic", 0))
    m = calculate_metrics(x, y, prior)
    vals = build_facts(x, prior, y, m, [])
    if x.get("ebitda") is None or vals.get("total_debt") is None:
        vals["negative_ebitda_leverage"] = None
    extra_rules, sector, sector_sources = sector_inputs(meta, p)
    vals.update(sector)
    for key in EVENTS:
        vals[key] = None
    conflicts = set(meta.get("conflicting_facts", []))

    def inputs(k):
        if k in sector_sources:
            return sector_sources[k], False
        if k in EVENTS:
            return [], False
        base = k.removesuffix("_change").removesuffix("_growth")
        keys = DEPS.get(base, base).split()
        if base == "interest_coverage":
            keys = ["ebit" if "ebit" in x else "operating_income", "interest_expense"]
        periods = [y, y - 1] if k != base else [y]
        groups = []
        bad = False
        for year in periods:
            for item in keys:
                if f"{year} {item}" in conflicts:
                    bad = True
                for raw in (
                    ["short_term_debt", "long_term_debt"]
                    if item == "total_debt"
                    and item not in (x if year == y else prior or {})
                    else [item]
                ):
                    group = [
                        {
                            "url": e.document,
                            "issuer": meta.get("cik"),
                            "value": e.value,
                            "unit": e.unit,
                            "filed": (meta.get("previous") or {}).get("filed")
                            if e.document == (meta.get("previous") or {}).get("url")
                            else meta.get("filed"),
                            "period": e.period,
                            "quote": e.source_text,
                            "verified": e.verified,
                        }
                        for e in refs.get(raw, [])
                        if e.fiscal_year == year
                    ]
                    groups.append(group)
        return ([v for g in groups for v in g] if all(groups) else []), bad

    checks = []
    extras = [
        {
            "id": i,
            "category": d,
            "severity": "critical",
            "conditions": [{"metric": k, "operator": "==", "value": True}],
            "rationale": k.replace("_", " ").capitalize() + " disclosed",
        }
        for i, d, k in EXTRA
    ]
    for rule in [*rules, *extras, *extra_rules]:
        d = {"accounting": "governance", "business_going_concern": "business"}.get(
            rule["category"], rule["category"]
        )
        rid = rule["id"]
        conds = rule["conditions"]
        keys = [c["metric"] for c in conds]
        applicable = (
            bool(p["weights"][d])
            and not (
                p["financial"]
                and rid.startswith("SOL_")
                and rid not in ("SOL_008", "SOL_DEFAULT")
            )
            and not (
                p["name"] == "Real estate / REIT"
                and rid in ("PRO_001", "PRO_007", "CFL_002", "CFL_003", "CFL_005")
            )
        )
        if (
            p["financial"]
            and not rid.startswith("FIN_")
            and d in {"liquidity", "cash_flow", "earnings_quality", "profitability"}
        ):
            applicable = False
        observed = {k: vals.get(k) for k in keys}
        missing = [k for k, v in observed.items() if v is None]
        src = {}
        bad = set()
        stale = set()
        for k in keys:
            src[k], conflict = inputs(k)
            if conflict:
                bad.add(k)
            if any(
                (e.get("filed") or "") > (meta.get("as_of") or "9999-12-31")
                or e.get("stale")
                for e in src[k]
            ):
                stale.add(k)

        def decide(c, trust=False, bad=bad, stale=stale, observed=observed, src=src):
            k = c["metric"]
            if (
                k in bad | stale
                or observed[k] is None
                or (
                    not trust and (not src[k] or not all(e["verified"] for e in src[k]))
                )
            ):
                return None
            return OPS[c["operator"]](observed[k], c["value"])

        tree = rule.get(
            "expression",
            {"op": rule.get("logic", "AND"), "args": list(range(len(conds)))},
        )
        passed = [decide(c, trust_unverified) for c in conds]
        result = expression(tree, passed)
        verified = expression(tree, [decide(c) for c in conds]) is not None
        status = (
            "NOT_APPLICABLE"
            if not applicable
            else "TRIGGERED"
            if result is True
            else "CLEAR"
            if result is False
            else "CONFLICTED"
            if bad
            else "STALE"
            if stale
            else "MISSING"
        )
        checks.append(
            {
                "id": rid,
                "dimension": d,
                "status": status,
                "evidence_state": STATES[status],
                "expression": tree,
                "conflicts": sorted(bad),
                "stale": sorted(stale),
                "dependencies": rule.get("inputs", "").split()
                or [v for key in keys for v in DEPS.get(key, key).split()],
                "applicable": applicable,
                "required": keys,
                "observed": observed,
                "missing": missing,
                "verified": verified,
                "conditions": conds,
                "rationale": rule["rationale"],
                "condition_results": passed,
                "sources": src,
                "severity": rule["severity"],
                "interpretation": rule["rationale"]
                if status == "TRIGGERED"
                else "Threshold not met"
                if status == "CLEAR"
                else "Outside profile"
                if not applicable
                else "Resolve inputs or verify the filing",
                "counterevidence": [
                    k for k, v in zip(keys, passed, strict=True) if v is False
                ],
                "impact": IMPACT[rule["severity"]],
            }
        )
    from .reassessment import investigate_gaps, supplements

    supplements(checks, meta, p)
    steps, run = investigate_gaps(checks, p, meta, pages, mode, budget)
    p["research"] = run
    p["steps"] = steps
    return checks, p


def combine(checks, p):
    # Monotone envelope. Missing checks can add anywhere from zero to full severity.
    eligible = [c for c in checks if c["applicable"]]
    done = [c for c in eligible if c["status"] in ("TRIGGERED", "CLEAR")]
    active = sorted(
        [c for c in done if c["status"] == "TRIGGERED"], key=lambda c: -c["impact"]
    )

    def score(values):
        ordered = sorted(values, reverse=True)
        return min(100, ordered[0] + sum(ordered[1:3]) * 0.14) if ordered else 0

    dims = []
    for d in DIMENSIONS:
        group = [c for c in eligible if c["dimension"] == d]
        seen = [c for c in done if c["dimension"] == d]
        hits = [c for c in active if c["dimension"] == d]
        gaps = [c for c in group if c not in seen]

        # Avoid charging twice for the same recurring funding weakness.
        def distinct(items):
            families = {}
            for c in items:
                family = (
                    "funding"
                    if c["id"]
                    in {"Q_FUNDING", "LIQ_001", "LIQ_005", "FIN_DEPOSIT_CHANGE"}
                    else "interest"
                    if c["id"] in {"SOL_004", "SOL_005"}
                    else c["id"]
                )
                families[family] = max(c["impact"], families.get(family, 0))
            return list(families.values())

        low = score(distinct(hits))
        high = score(distinct(hits + gaps))
        dims.append(
            {
                "name": d,
                "score": round(low, 2) if seen else None,
                "rating": rating(low if seen else None),
                "applicable": len(group),
                "executed": len(seen),
                "drivers": [c["id"] for c in hits],
                "clear": [c["id"] for c in seen if c["status"] == "CLEAR"],
                "unresolved": [c["id"] for c in gaps],
                "bounds": [low, high],
                "scope": "Observed checks only" if group else "Outside profile",
            }
        )

    def aggregate(i):
        total = sum(p["weights"][d["name"]] for d in dims if d["applicable"])
        avg = sum(d["bounds"][i] * p["weights"][d["name"]] for d in dims) / max(
            total, 1
        )
        peak = max(d["bounds"][i] for d in dims)
        floor = max(
            (
                c["impact"]
                for c in eligible
                if c["severity"] == "critical"
                and c["id"] != "SOL_008"
                and (c in active or (i and c not in done))
            ),
            default=0,
        )
        # A book deficit alone can reflect repurchases. Require simultaneous
        # negative operating cash and a working capital deficit for a crisis floor.
        ids = {c["id"] for c in eligible if c in active or (i and c not in done)}
        if {"CFL_001", "LIQ_005", "SOL_008"} <= ids:
            floor = max(floor, 80)
        elif {"CFL_001", "LIQ_005"} <= ids:
            floor = max(floor, 60)
        return round(max(floor, 0.55 * avg + 0.45 * peak), 1)

    lo, hi = aggregate(0), aggregate(1)
    covered = sum(bool(d["executed"]) for d in dims)
    sector_done = {c["id"] for c in done if c["id"].startswith("FIN_")}
    anchors = {
        "FIN_BOOK_CAPITAL_CHANGE",
        "FIN_ASSET_RETURN",
        "FIN_DEPOSIT_CHANGE" if p["name"] == "Banking" else "FIN_PREMIUM_CHANGE",
    }
    sector_ok = anchors <= sector_done and len(sector_done) >= 5
    enough = (
        covered >= 3 and (sector_ok if p["financial"] else len(done) >= 8)
    ) or lo >= 80
    point = lo if enough else None

    def fraction(n, k):
        return round(n / k, 4) if k else None

    quality = {
        "data_availability": fraction(
            sum(not c["missing"] for c in eligible), len(eligible)
        ),
        "check_completion": fraction(len(done), len(eligible)),
        "verified_coverage": fraction(sum(c["verified"] for c in done), len(eligible)),
        "material_support": fraction(sum(c["verified"] for c in active), len(active)),
        "dimension_coverage": fraction(
            covered, sum(bool(d["applicable"]) for d in dims)
        ),
    }
    risk = {
        "score": point,
        "policy": POLICY,
        "rating": rating(point),
        "sensitivity_range": [lo, hi],
        "stable": enough and rating(lo) == rating(hi),
        "scope": "Observed risk burden. Missing checks range from clear to full severity. No probability interpretation.",
    }
    return risk, dims, quality, active
