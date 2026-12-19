"""Consolidated 10-K bank diagnostics. No proxy for regulatory capital or liquidity."""

import math
from datetime import date

from .domain import Metric, RuleSignal
from .rules import OPS

BANK_SICS = {6021, 6022, 6029, 6035, 6036, 6712}

# Key, inputs, formula, function, trigger, domain, next check.
# Changes use the same accession's comparative column. Ratios use raw USD.
SPECS = (
    (
        "bank_net_loans_to_deposits",
        "loans_net deposits",
        "loans_net / deposits",
        lambda l, d: l / d,
        ">",
        1,
        "liquidity",
        "Net loans exceed deposits. Inspect wholesale funding and maturities.",
    ),
    (
        "bank_deposit_yoy",
        "deposits prior_deposits",
        "deposits / prior_deposits - 1",
        lambda d, p: d / p - 1,
        "<",
        0,
        "liquidity",
        "Deposits declined. Check deposit mix and replacement funding.",
    ),
    (
        "bank_interest_yoy",
        "net_interest prior_net_interest",
        "net_interest / prior_net_interest - 1",
        lambda n, p: n / p - 1,
        "<",
        0,
        "profitability",
        "Net interest income declined. Inspect funding costs and repricing.",
    ),
    (
        "bank_return_on_assets",
        "net_income total_assets prior_total_assets",
        "net_income / mean(total_assets, prior_total_assets)",
        lambda n, a, p: 2 * n / (a + p),
        "<",
        0,
        "profitability",
        "A net loss reduced returns on average assets.",
    ),
    (
        "bank_equity_delta",
        "shareholder_equity total_assets prior_shareholder_equity prior_total_assets",
        "shareholder_equity / total_assets - prior_shareholder_equity / prior_total_assets",
        lambda e, a, b, p: e / a - b / p,
        "<",
        0,
        "solvency_leverage",
        "The book equity ratio fell. Reconcile balance-sheet growth and distributions.",
    ),
    (
        "bank_allowance_delta",
        "loan_allowance loans_net prior_loan_allowance prior_loans_net",
        "loan_allowance / (loans_net + loan_allowance) - prior_loan_allowance / (prior_loans_net + prior_loan_allowance)",
        lambda a, n, b, p: a / (n + a) - b / (p + b),
        "<",
        0,
        "earnings_quality",
        "Allowance share of loans fell. Check loan mix, credit quality and charge-offs.",
    ),
)
KEYS = {s[0] for s in SPECS}


def requirements(keys, year):
    return [
        (k.removeprefix("prior_"), year - int(k.startswith("prior_"))) for k in keys
    ]


def bank_metrics(current, previous, year, source_map, document):
    result = {}
    # A comparison must use annual columns from one document.
    periods = {
        y: {
            e.period
            for k in (
                "total_assets",
                "deposits",
                "loans_net",
                "loan_allowance",
                "net_interest",
                "shareholder_equity",
                "net_income",
            )
            for e in source_map.get(k, ())
            if e.fiscal_year == y and e.document == document
        }
        for y in (year, year - 1)
    }

    def closing(y):
        try:
            d = date.fromisoformat(next(iter(periods[y])))
        except (ValueError, TypeError, StopIteration):
            return None
        return d if d.year == y and len(periods[y]) == 1 else None

    now, prior = closing(year), closing(year - 1)
    for key, names, formula, fn, *_ in SPECS:
        amounts = {}
        for name, (item, y) in zip(
            names.split(), requirements(names.split(), year), strict=True
        ):
            v = (current if year == y else previous or {}).get(item)
            refs = [e for e in source_map.get(item, []) if e.fiscal_year == y]
            ok = (
                v is not None
                and math.isfinite(v)
                and now is not None
                and (
                    y == year
                    or (prior is not None and 350 <= (now - prior).days <= 380)
                )
                and len(refs) == 1
                and refs[0].document == document
                and refs[0].value == v
                and refs[0].unit == "USD"
                and refs[0].verified
                and refs[0].source == "SEC Inline XBRL"
                and refs[0].verification_status == "verified"
            )
            if ok and item in {"total_assets", "deposits", "loans_net"}:
                ok = v > 0
            if ok and (name == "prior_net_interest" or item == "loan_allowance"):
                ok = v > 0 if name == "prior_net_interest" else v >= 0
            amounts[name] = v if ok else None
        value = None if None in amounts.values() else fn(*amounts.values())
        if value is not None and not math.isfinite(value):
            value = None
        result[key] = Metric(
            key,
            value,
            formula,
            amounts,
            year,
            "Verify same-filing USD inputs and positive denominators."
            if value is None
            else None,
        )
    return result


def bank_checks(metrics):
    rows = []
    for i, (key, _, _, _, op, limit, *_) in enumerate(SPECS, 1):
        metric = metrics[key]
        value = metric["value"]
        rows.append(
            {
                "rule": f"BANK_{i:03}",
                "metric": key,
                "value": value,
                "operator": op,
                "threshold": limit,
                "basis": "exact" if value is not None else "unresolved",
                "status": "open"
                if value is None
                else "alert"
                if OPS[op](value, limit)
                else "clear",
                "missing": [k for k, v in metric["inputs"].items() if v is None],
            }
        )
    return rows


def bank_signals(metrics):
    rows = bank_checks({k: vars(metrics[k]) for k in KEYS})
    return [
        RuleSignal(
            q["rule"],
            domain,
            "medium",
            9,
            action,
            [f"{q['metric']}={q['value']} {q['operator']} {q['threshold']}"],
            [],
        )
        for q, (*_, domain, action) in zip(rows, SPECS, strict=True)
        if q["status"] == "alert"
    ]
