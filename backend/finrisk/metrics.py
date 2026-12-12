from __future__ import annotations

import math

from .domain import Metric


def resolve_total_debt(values: dict[str, float | None]) -> tuple[float | None, tuple[str, ...]]:
    direct = values.get("total_debt")
    if direct is not None:
        return direct, ("total_debt",)
    # SEC components have already passed through the filing-aware resolver.
    # A missing aggregate there cannot be reconstructed from partial components.
    if any(k in values for k in ("commercial_paper", "borrowings", "term_debt", "current_maturities")):
        return None, ("total_debt",)
    short_term = values.get("short_term_debt")
    long_term = values.get("long_term_debt")
    if short_term is None or long_term is None:
        return None, ("short_term_debt", "long_term_debt")
    return short_term + long_term, ("short_term_debt", "long_term_debt")


def _safe_div(a: float | None, b: float | None) -> float | None:
    """Return ``a / b``, or ``None`` when the result is undefined or non-finite.

    Guarding only ``b == 0`` is not enough. A denormal denominator such as
    ``1e-300`` produces ``inf``, which then leaks into rule comparisons
    (silently non-triggering), into evidence strings, and finally into
    ``json.dumps`` as the invalid token ``Infinity`` that both browser
    ``JSON.parse`` and Postgres ``jsonb`` reject. A non-finite result is treated
    as "not reliably computable" and surfaced as ``None`` (missing), never as a
    number.
    """
    if a is None or b is None or b == 0:
        return None
    try:
        result = a / b
    except (ZeroDivisionError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def growth_ratio(current: float | None, prior: float | None) -> float | None:
    """Period-on-period growth, or ``None`` when it is not defined.

    Shared by `calculate_metrics` and `facts.build_facts` so both derive growth
    the same way. Growth is undefined when the prior value is missing or zero,
    when it is negative (a prior-period loss closing from -100 to -50 is not
    "+50% growth"; dividing by |prior| reports improvement for two losses and
    flips rules such as PRO_006), and when the quotient is non-finite, which a
    denormal prior such as 1e-320 would otherwise produce as `inf`.
    """
    if current is None or prior in (None, 0) or prior < 0:
        return None
    return _safe_div(current - prior, abs(prior))


def _metric(name, value, formula, inputs, year, reason=None):
    missing = [k for k, v in inputs.items() if v is None]
    if reason is None:
        reason = f"Required input(s) not reliably identified: {', '.join(missing)}." if missing else ("Denominator is zero." if value is None else None)
    return Metric(name, value, formula, inputs, year, reason)


def calculate_metrics(v: dict[str, float | None], year: int, previous: dict[str, float | None] | None = None) -> dict[str, Metric]:
    debt, debt_keys = resolve_total_debt(v)
    capex = v.get("capital_expenditure")
    fcf = None if v.get("operating_cash_flow") is None or capex is None else v["operating_cash_flow"] - abs(capex)
    # `dict.get(key, default)` only falls back when the key is *absent*. This
    # codebase uses `None` for "missing", and a present-but-None `ebit` must not
    # shadow a usable `operating_income`.
    ebit = v.get("ebit")
    if ebit is None:
        ebit = v.get("operating_income")
    # Cash conversion from earnings is undefined when reported earnings are not
    # positive: a positive CFO over a negative NI yields a large negative ratio
    # (false "weak conversion" for a company that is in fact converting cash),
    # while two negatives yield a reassuring positive ratio. Neither is a
    # meaningful signal, so the ratio is withheld.
    net_income = v.get("net_income")
    cfo_to_net_income = (
        None
        if net_income is None or net_income <= 0
        else _safe_div(v.get("operating_cash_flow"), net_income)
    )
    # Non-positive EBITDA makes leverage unbounded, not low. Returning the raw
    # negative ratio let the most leveraged companies slip under `SOL_006`
    # (`debt_to_ebitda > 5.0`). The ratio is withheld as undefined and the adverse
    # condition is surfaced as a boolean fact (`negative_ebitda_leverage`) so an
    # explicit rule can fire instead of the company being silently exempt.
    ebitda = v.get("ebitda")
    if ebitda is None or ebitda <= 0:
        debt_to_ebitda = None
    else:
        debt_to_ebitda = _safe_div(debt, ebitda)
    cogs = None if v.get("revenue") is None or v.get("gross_profit") is None else v["revenue"] - v["gross_profit"]
    def average_balance(key):
        current=v.get(key); prior=previous.get(key) if previous else None
        return current if prior is None or current is None else (current+prior)/2
    avg_assets = average_balance("total_assets")
    avg_equity = average_balance("shareholder_equity")
    avg_ar = average_balance("accounts_receivable")
    avg_inventory = average_balance("inventory")
    avg_ap = average_balance("accounts_payable")
    m: dict[str, Metric] = {}
    specs = {
      "current_ratio": (_safe_div(v.get("current_assets"), v.get("current_liabilities")), "current_assets / current_liabilities", {"current_assets":v.get("current_assets"),"current_liabilities":v.get("current_liabilities")}),
      "quick_ratio": (_safe_div(None if v.get("current_assets") is None or v.get("inventory") is None else v["current_assets"]-v["inventory"], v.get("current_liabilities")), "(current_assets - inventory) / current_liabilities", {"current_assets":v.get("current_assets"),"inventory":v.get("inventory"),"current_liabilities":v.get("current_liabilities")}),
      "cash_ratio": (_safe_div(v.get("cash"), v.get("current_liabilities")), "cash / current_liabilities", {"cash":v.get("cash"),"current_liabilities":v.get("current_liabilities")}),
      "working_capital": (None if v.get("current_assets") is None or v.get("current_liabilities") is None else v["current_assets"]-v["current_liabilities"], "current_assets - current_liabilities", {"current_assets":v.get("current_assets"),"current_liabilities":v.get("current_liabilities")}),
      "debt_to_equity": (_safe_div(debt, v.get("shareholder_equity")), "total_debt / shareholder_equity", {**{key:v.get(key) for key in debt_keys},"shareholder_equity":v.get("shareholder_equity")}),
      "debt_to_assets": (_safe_div(debt, v.get("total_assets")), "total_debt / total_assets", {**{key:v.get(key) for key in debt_keys},"total_assets":v.get("total_assets")}),
      "liabilities_to_assets": (_safe_div(v.get("total_liabilities"),v.get("total_assets")), "total_liabilities / total_assets", {"total_liabilities":v.get("total_liabilities"),"total_assets":v.get("total_assets")}),
      "net_debt": (None if debt is None or v.get("cash") is None else debt-v["cash"], "total_debt - cash", {**{key:v.get(key) for key in debt_keys},"cash":v.get("cash")}),
      "interest_coverage": (_safe_div(ebit, v.get("interest_expense")), "EBIT / interest_expense", {"EBIT":ebit,"interest_expense":v.get("interest_expense")}),
      "debt_to_ebitda": (debt_to_ebitda, "total_debt / EBITDA", {**{key:v.get(key) for key in debt_keys},"EBITDA":ebitda}),
      "gross_margin": (_safe_div(v.get("gross_profit"),v.get("revenue")), "gross_profit / revenue", {"gross_profit":v.get("gross_profit"),"revenue":v.get("revenue")}),
      "operating_margin": (_safe_div(v.get("operating_income"),v.get("revenue")), "operating_income / revenue", {"operating_income":v.get("operating_income"),"revenue":v.get("revenue")}),
      "net_margin": (_safe_div(v.get("net_income"),v.get("revenue")), "net_income / revenue", {"net_income":v.get("net_income"),"revenue":v.get("revenue")}),
      "roa": (_safe_div(v.get("net_income"),avg_assets), "net_income / average_total_assets" if previous and previous.get("total_assets") is not None else "net_income / ending_total_assets (single-year proxy)", {"net_income":v.get("net_income"),"assets_basis":avg_assets}),
      "roe": (_safe_div(v.get("net_income"),avg_equity), "net_income / average_shareholder_equity" if previous and previous.get("shareholder_equity") is not None else "net_income / ending_shareholder_equity (single-year proxy)", {"net_income":v.get("net_income"),"equity_basis":avg_equity}),
      "cfo_to_net_income": (cfo_to_net_income, "operating_cash_flow / net_income", {"operating_cash_flow":v.get("operating_cash_flow"),"net_income":v.get("net_income")}),
      "free_cash_flow": (fcf, "operating_cash_flow - abs(capital_expenditure)", {"operating_cash_flow":v.get("operating_cash_flow"),"capital_expenditure":capex}),
      "fcf_margin": (_safe_div(fcf,v.get("revenue")), "free_cash_flow / revenue", {"free_cash_flow":fcf,"revenue":v.get("revenue")}),
      "receivable_days": (_safe_div(avg_ar,v.get("revenue"))*365 if _safe_div(avg_ar,v.get("revenue")) is not None else None, "average_accounts_receivable / revenue * 365" if previous and previous.get("accounts_receivable") is not None else "ending_accounts_receivable / revenue * 365 (single-year proxy)", {"receivables_basis":avg_ar,"revenue":v.get("revenue")}),
      "inventory_days": (_safe_div(avg_inventory,cogs)*365 if _safe_div(avg_inventory,cogs) is not None else None, "average_inventory / COGS * 365" if previous and previous.get("inventory") is not None else "ending_inventory / COGS * 365 (single-year proxy)", {"inventory_basis":avg_inventory,"COGS":cogs}),
      "payable_days": (_safe_div(avg_ap,cogs)*365 if _safe_div(avg_ap,cogs) is not None else None, "average_accounts_payable / COGS * 365" if previous and previous.get("accounts_payable") is not None else "ending_accounts_payable / COGS * 365 (single-year proxy)", {"payables_basis":avg_ap,"COGS":cogs}),
    }
    for name,(value,formula,inputs) in specs.items(): m[name]=_metric(name,value,formula,inputs,year)
    if net_income is not None and net_income <= 0:
        m["cfo_to_net_income"].missing_reason = "Cash conversion requires positive net income."
    if ebitda is not None and ebitda <= 0 and debt_to_ebitda is None:
        m["debt_to_ebitda"] = _metric(
            "debt_to_ebitda", None, m["debt_to_ebitda"].formula, m["debt_to_ebitda"].inputs, year,
            reason="EBITDA is non-positive; leverage is unbounded rather than low.",
        )
    if all(m[x].value is not None for x in ("receivable_days","inventory_days","payable_days")):
        val=m["receivable_days"].value+m["inventory_days"].value-m["payable_days"].value
        m["cash_conversion_cycle"]=_metric(
            "cash_conversion_cycle",
            val,
            "receivable_days + inventory_days - payable_days",
            {
                "receivable_days": m["receivable_days"].value,
                "inventory_days": m["inventory_days"].value,
                "payable_days": m["payable_days"].value,
            },
            year,
        )
    else: m["cash_conversion_cycle"]=_metric("cash_conversion_cycle",None,"receivable_days + inventory_days - payable_days",{"components":None},year)
    if previous:
        for key in ("revenue","net_income","operating_cash_flow","free_cash_flow","total_debt","cash","accounts_receivable","inventory"):
            current = fcf if key=="free_cash_flow" else debt if key=="total_debt" else v.get(key)
            if key=="free_cash_flow":
                prev = None if previous.get("operating_cash_flow") is None or previous.get("capital_expenditure") is None else previous["operating_cash_flow"]-abs(previous["capital_expenditure"])
            elif key=="total_debt":
                prev, _ = resolve_total_debt(previous)
            else: prev = previous.get(key)
            # See `growth_ratio`: undefined across a sign change or on a denormal
            # prior, which would otherwise publish `inf` as a growth rate.
            value = growth_ratio(current, prev)
            m[f"{key}_growth"]=_metric(f"{key}_growth",value,f"({key}_current - {key}_prior) / abs({key}_prior)",{"current":current,"prior":prev},year,
                reason="Growth requires a positive prior value." if prev is not None and prev <= 0 else None)
    return m
