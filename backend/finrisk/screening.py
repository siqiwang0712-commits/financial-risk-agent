"""Answer individual annual questions from verified amounts, without authorizing a company.

An upper (lower) bound proves a strict low (high) alert only when the
entire feasible range triggers it. Unknown operands are never imputed.
"""

import math
from functools import cache

from .metrics import calculate_metrics
from .resources import runtime_data_file
from .rules import OPS, RuleEngine

# All tests are existing policy conditions. No second set of thresholds.
BALANCE_PROOF = "liability-ceiling/v1"
COMPONENT_PROOF = "liability-ceiling/v2"
LIQUIDITY_PROOF = "liquid-assets-floor/v1"
CHECKS = ("LIQ_002", "LIQ_003", "SOL_002", "PRO_002", "CFL_002", "CFL_007")
DENOMINATORS = {
    "current_ratio": "current_liabilities",
    "quick_ratio": "current_liabilities",
    "debt_to_assets": "total_assets",
    "operating_margin": "revenue",
    "cfo_to_net_income": "net_income",
}


@cache
def conditions():
    rules = RuleEngine.from_file(runtime_data_file("rules", "rules.json")).rules
    return {
        rule["id"]: rule["conditions"][0]
        for rule in rules
        if rule["id"] in CHECKS and len(rule["conditions"]) == 1
    }


def verified_amounts(inputs, period, *, keep_component=False):
    """Reconstruct only same-document, same-period USD amounts in frozen inputs."""
    result = {}
    for key, value in inputs["current"].items():
        refs = [
            e
            for e in inputs.get("source_map", {}).get(key, [])
            if e["period"] == period
        ]
        if not refs or not all(
            e["document"] == inputs["document"]
            and e["source"] == "SEC Inline XBRL"
            and e["verified"]
            and e["verification_status"] == "verified"
            and e["unit"] == "USD"
            and e["value"] is not None
            for e in refs
        ):
            continue
        if (
            value is not None
            and math.isfinite(value)
            and sum(e["value"] for e in refs) == value
        ):
            result[key] = value
    # A disputed term balance cannot prove even a lower bound.
    raw = inputs["current"]
    if (
        "term_debt" in result
        and raw.get("current_maturities") is not None
        and raw.get("long_term_debt") is not None
        and not math.isclose(
            result["term_debt"],
            raw["current_maturities"] + raw["long_term_debt"],
            rel_tol=1e-9,
            abs_tol=0.01,
        )
    ):
        del result["term_debt"]
    # Do not certify a term-only aggregate from an older runtime.
    if "total_debt" in result and (
        "term_debt" not in result
        or "short_term_debt" not in result
        or result["term_debt"] + result["short_term_debt"] != result["total_debt"]
    ):
        del result["total_debt"]
    # Do not let the generic (non-SEC) metric fallback rebuild a missing aggregate.
    if not keep_component:
        result.pop("long_term_debt", None)
    return result


def _partial(key, values, metrics, threshold):
    """Return a one-sided bound and the missing amount that would cross the line."""
    if (
        key == "free_cash_flow"
        and (cash := values.get("operating_cash_flow")) is not None
    ):
        return "upper", cash, "capital_expenditure", cash - threshold
    if key == "quick_ratio" and (ratio := metrics["current_ratio"].value) is not None:
        return (
            "upper",
            ratio,
            "inventory",
            values["current_assets"] - threshold * values["current_liabilities"],
        )
    if (
        key == "debt_to_assets"
        and (term := values.get("term_debt")) is not None
        and values.get("short_term_debt") is None
    ):
        assets = values["total_assets"]
        return "lower", term / assets, "short_term_debt", threshold * assets - term
    return None, None, None, None


def evaluate_checks(values):
    """Pure numeric kernel. The caller chooses which evidence is admissible."""
    # The six screens are single-period. No growth estimates enter this view.
    metrics = calculate_metrics(values, 0)
    rows = []
    for rid in CHECKS:
        rule = conditions()[rid]
        key, op, threshold = rule["metric"], rule["operator"], rule["value"]
        metric = metrics[key]
        missing = [k for k, amount in metric.inputs.items() if amount is None]
        denominator = DENOMINATORS.get(key)
        value = metric.value
        basis, status = "exact", "open"
        sensitivity = {}
        if denominator and (values.get(denominator) or 0) <= 0:
            value = None
            if denominator not in missing:
                missing.append(denominator)
        elif value is None and missing:
            basis, bound, field, crossing = _partial(key, values, metrics, threshold)
            if (basis, op) in {("upper", "<"), ("lower", ">")}:
                if OPS[op](bound, threshold):
                    value = bound
                elif math.isfinite(crossing) and crossing >= 0:
                    sensitivity = {"if_above": field, "crossing_usd": crossing}
                if field == "short_term_debt":
                    missing = [field]
        if value is not None and math.isfinite(value):
            status = "alert" if OPS[op](value, threshold) else "clear"
        else:
            basis, value = "unresolved", None
        rows.append(
            {
                "rule": rid,
                "metric": key,
                "operator": op,
                "threshold": threshold,
                "basis": basis,
                "value": value,
                "status": status,
                "missing": missing,
                **sensitivity,
            }
        )
    return rows


def annual_checks(inputs, period):
    return evaluate_checks(verified_amounts(inputs, period))


def filing_checks(inputs, context):
    """Only a disclosed subtotal can cap undisclosed current borrowings.

    Under the screen's carrying-value definition, short borrowings are a
    nonnegative component of current liabilities. Counting all current
    liabilities on top of term debt deliberately overcounts maturities.
    """
    values = verified_amounts(
        inputs,
        context["period"],
        keep_component=context.get("balance_proof") == COMPONENT_PROOF,
    )
    # A noncurrent balance alone must never enter the generic debt estimator.
    component = values.pop("long_term_debt", None)
    rows = evaluate_checks(values)
    if (
        context.get("liquidity_proof") == LIQUIDITY_PROOF
        and context.get("html_sha256")
        and not context["conflicting_facts"]
        and inputs.get("entity_type") in ("industrial", "non_manufacturer")
        and inputs["current"].get("inventory") is None
    ):
        quick = next(q for q in rows if q["rule"] == "LIQ_003")
        _liquid_floor(inputs, context["period"], values, quick)
    debt = next(row for row in rows if row["metric"] == "debt_to_assets")
    keys = ("term_debt", "current_liabilities", "total_assets")
    if (
        debt["status"] == "open"
        and not context["conflicting_facts"]
        and inputs["current"].get("short_term_debt") is None
        and inputs["current"].get("total_debt") is None
        and all(values.get(k) is not None and values[k] >= 0 for k in keys)
        and values["total_assets"] > 0
    ):
        term, current, assets = (values[k] for k in keys)
        upper = (term + current) / assets
        if upper <= debt["threshold"]:
            debt.pop("crossing_usd", None)
            debt.pop("if_above", None)
            debt.update(
                basis="upper",
                status="clear",
                value=upper,
                missing=["short_term_debt"],
                bound_inputs=list(keys),
            )
    if (
        debt["status"] == "open"
        and context.get("balance_proof") in (BALANCE_PROOF, COMPONENT_PROOF)
        and context.get("html_sha256")
        and not context["conflicting_facts"]
        and inputs.get("entity_type") in ("industrial", "non_manufacturer")
        and debt["operator"] == ">"
    ):
        _liability_ceiling(inputs["current"], values, debt, component)
    return rows


def _liability_ceiling(raw, values, debt, component):
    """Prove a non-trigger for carrying debt only, never infer an exact amount."""
    keys = (
        "total_assets",
        "total_liabilities",
        "current_liabilities",
        "shareholder_equity",
    )
    if not all(k in values for k in keys) or raw.get("total_debt") is not None:
        return
    assets, liabilities, current, equity = (values[k] for k in keys)
    if not (
        assets > 0
        and 0 <= current <= liabilities
        and assets == liabilities + equity
        and liabilities / assets < debt["threshold"] - 1e-10
    ):
        return
    # Never recover from a disputed or downgraded debt observation via the cap.
    if raw.get("long_term_debt") is not None:
        if component is None or not 0 <= component <= liabilities - current:
            return
        term = values.get("term_debt")
        due = values.get("current_maturities", 0)
        if component + due + values.get("short_term_debt", 0) > liabilities or (
            term is not None and component + due > term
        ):
            return
        keys += ("long_term_debt",)
    for key in (
        "term_debt",
        "current_maturities",
        "short_term_debt",
        "borrowings",
        "commercial_paper",
    ):
        limit = liabilities if key == "term_debt" else current
        if raw.get(key) is not None and not (
            key in values and 0 <= values[key] <= limit
        ):
            return
    if (
        values.get("current_maturities", 0) > values.get("term_debt", liabilities)
        or values.get("current_maturities", 0) + values.get("short_term_debt", 0)
        > current
        or values.get("term_debt", 0) + values.get("short_term_debt", 0) > liabilities
    ):
        return
    debt.pop("crossing_usd", None)
    debt.pop("if_above", None)
    debt.update(
        basis="upper",
        status="clear",
        value=liabilities / assets,
        bound_inputs=list(keys),
    )


def _liquid_floor(inputs, period, values, row):
    """Current cash and trade receivables are disjoint non-inventory assets."""
    tags = {
        "cash": "CashAndCashEquivalentsAtCarryingValue",
        "accounts_receivable": "AccountsReceivableNetCurrent",
        "current_assets": "AssetsCurrent",
        "current_liabilities": "LiabilitiesCurrent",
    }
    if (
        row["status"] != "open"
        or row["missing"] != ["inventory"]
        or row["operator"] != "<"
    ):
        return
    for key, tag in tags.items():
        if key not in values or values[key] <= 0:
            return
        refs = [e for e in inputs["source_map"][key] if e["period"] == period]
        if len(refs) != 1 or not refs[0].get("source_text", "").startswith(
            f"us-gaap:{tag}="
        ):
            return
    liquid = values["cash"] + values["accounts_receivable"]
    floor = liquid / values["current_liabilities"]
    if (
        liquid <= values["current_assets"]
        and math.isfinite(floor)
        and floor > row["threshold"] + 1e-10
    ):
        row.pop("crossing_usd", None)
        row.pop("if_above", None)
        row.update(basis="lower", status="clear", value=floor, bound_inputs=list(tags))
