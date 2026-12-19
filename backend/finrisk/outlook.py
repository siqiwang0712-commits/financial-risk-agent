"""Read-only historical deterioration ranking. No dependency on decision policy."""

import hashlib
import json
import math
import struct
from bisect import bisect_left, bisect_right
from functools import cache
from pathlib import Path

MODEL = Path(__file__).with_name("outlook.json")
MODEL_SHA = "4fe39090db2800dc3db5d6de69b208c4b348b5757535c51e581af8c20f152b1a"
CORE = ("total_assets", "net_income", "operating_cash_flow")


def eligible(v):
    return (v.get("total_assets") or 0) > 0 and all(v.get(k) is not None for k in CORE)


def features(current, prior):
    """Scale by positive assets or sales. Keep a loss distinct from a missing number."""

    def divide(x, y):
        return None if x is None or not y or y <= 0 else x / y

    def delta(x, y):
        return None if x is None or y is None else x - y

    def ratios(v):
        assets, income, ocf = (v.get(k) for k in CORE)
        revenue, capex = v.get("revenue"), v.get("capital_expenditure")
        return {
            "size": math.log(assets) if assets and assets > 0 else None,
            "sales": divide(revenue, assets),
            "profit": divide(income, assets),
            "cash_flow": divide(ocf, assets),
            "accruals": divide(delta(income, ocf), assets),
            "free_cash": divide(
                delta(ocf, abs(capex) if capex is not None else None), assets
            ),
            "investment": divide(abs(capex) if capex is not None else None, assets),
            "margin": divide(income, revenue),
            "operating_margin": divide(v.get("operating_income"), revenue),
            "equity": divide(v.get("shareholder_equity"), assets),
            "current_ratio": divide(
                v.get("current_assets"), v.get("current_liabilities")
            ),
            "receivables": divide(v.get("accounts_receivable"), assets),
            "inventory": divide(v.get("inventory"), assets),
            "retained": divide(v.get("retained_earnings"), assets),
        }

    prior = prior or {}
    now, old = ratios(current), ratios(prior)
    return {
        **now,
        **{"change_" + k: delta(v, old[k]) for k, v in now.items()},
        "sales_growth": divide(
            delta(current.get("revenue"), prior.get("revenue")), prior.get("revenue")
        ),
    }


@cache
def model():
    data = MODEL.read_bytes()
    if hashlib.sha256(data).hexdigest() != MODEL_SHA:
        raise ValueError("Ranking model identity mismatch")
    return json.loads(data)


def rank(v, artifact):
    """Tree paths exactly decompose the fitted margin relative to root values."""
    keys = artifact["features"]
    # sklearn applies splits to float32 values.
    x = [
        struct.unpack("f", struct.pack("f", v[k] if v[k] is not None else m))[0]
        for k, m in zip(keys, artifact["medians"], strict=True)
    ]
    shifts = [0.0] * len(x)
    score = artifact["offset"]
    for tree in artifact["trees"]:
        i = 0
        while tree[i][0] >= 0:
            feature, cut, left, right, base = tree[i]
            i = left if x[feature] <= cut else right
            shifts[feature] += tree[i][-1] - base
        score += tree[i][-1]
    return score, dict(zip(keys, shifts, strict=True))


def outlook(inputs, context):
    from .screening import verified_amounts

    if (
        inputs["entity_type"] not in ("industrial", "non_manufacturer")
        or not context["sic"]
        or 6000 <= int(context["sic"]) < 7000
        or not context["html_sha256"]
        or context["conflicting_facts"]
    ):
        return None
    current = verified_amounts(inputs, context["period"])
    if not eligible(current) or context["filed"] < "2024-07-01":
        return None
    prior_dates = {
        e["period"]
        for e in inputs["source_map"].get("total_assets", [])
        if e["fiscal_year"] == inputs["year"] - 1
    }
    prior = (
        verified_amounts(
            {**inputs, "current": inputs.get("previous") or {}}, prior_dates.pop()
        )
        if len(prior_dates) == 1
        else {}
    )
    v = features(current, prior)
    artifact = model()
    score, shifts = rank(v, artifact)
    reference = artifact["reference"]
    percentile = (
        50
        * (bisect_left(reference, score) + bisect_right(reference, score))
        / len(reference)
    )
    return {
        "target": "financial_deterioration_12m",
        "scope": "HISTORICAL_RANK_ONLY",
        "model_sha256": MODEL_SHA,
        "percentile": round(percentile, 1),
        "reference_n": len(reference),
        "observed": sum(x is not None for x in v.values()),
        "total": len(v),
        "features": v,
        "margin": score,
        "contributions": shifts,
    }
