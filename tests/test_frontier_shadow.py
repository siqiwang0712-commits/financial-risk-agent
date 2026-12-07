import hmac
import math
from dataclasses import asdict, replace
from datetime import UTC, datetime
from itertools import product

import pytest
from finrisk.assurance.frontier import Scenario, frontier, paired_cost
from finrisk.assurance.risk_control import BudgetDesign, Row, Study, digest, upper
from finrisk.assurance.shadow import Record, Registry, inspect_shadow


def pair(p, t):
    return tuple(
        Scenario(m / 2, y, (y ^ a, y ^ b))
        for y in range(2)
        for (a, b), m in zip(
            product(range(2), repeat=2), (1 - 2 * p + t, p - t, p - t, t), strict=True
        )
        if m
    )


def test_closed_form_against_history_flow():
    for p in (0.125, 0.25, 0.375):
        for t in (0, p / 4, p):
            for eps in (0, p / 2, p):
                for budget in (0, 0.5, 1.5, 3):
                    result = frontier(
                        pair(p, t), (2, 1), budget, eps, paths=((0,), (1,)), depth=2
                    )
                    lo, hi = 0.0, 1.0
                    for _ in range(50):
                        mid = (lo + hi) / 2
                        if paired_cost(p, t, eps, mid) <= budget:
                            lo = mid
                        else:
                            hi = mid
                    assert result["coverage"] == pytest.approx(lo, abs=1e-8)
                    assert result["cost"] <= budget + 1e-8
                    if not lo:
                        assert result["risk"] is None


def test_support_failure_referral_and_limit():
    worlds = (Scenario(0.5, 1, (1, -1)), Scenario(0.5, 0, (0, 0)))
    for rule in ("exact", "information", "gain", "static"):
        x = frontier(
            worlds, (1, 1), 3, 0, paths=((0, 1),), depth=2, rule=rule, review_floor=0.5
        )
        assert x["coverage"] == pytest.approx(0.5)
        assert x["review"] >= 0.5
    with pytest.raises(ValueError):
        frontier(worlds, (1, 1), 2, 0.1, paths=((0,),), depth=2, limit=1)
    with pytest.raises(ValueError):
        paired_cost(0.2, 0.3, 0.1, 0.5)
    with pytest.raises(ValueError):
        frontier(worlds, (1, 1), math.nan, 0.1, paths=((0,),), depth=2)


def test_authenticated_replay():
    record = Record(
        "m",
        "prompt",
        "code",
        "queries",
        "verify",
        "stop",
        "reference",
        "iid",
        "USD",
        "2021-01-01T00:00+00:00",
        "2022-01-01T00:00+00:00",
        "2023-01-01T00:00+00:00",
        "2025-01-01T00:00+00:00",
        "a",
        "b",
    )
    s = Study("demo", "fixture", (record.selector(),), 0.1, 0.05, True, True)
    d = BudgetDesign(s, 2, 2, 0.5)
    rows = tuple(Row(f"{i:010}", True, (True,)) for i in range(1, 101))
    fees = ((1,),) * 100
    r = replace(
        record,
        design_hash=digest(asdict(d)),
        data_hash=digest([[asdict(x) for x in rows], fees]),
    )
    key = bytes(range(32))
    reg = Registry(r, hmac.digest(key, digest(asdict(r)).encode(), "sha256").hex())
    args = {
        "registry": reg,
        "key": key,
        "design": d,
        "rows": rows,
        "fees": fees,
        "now": datetime(2024, 1, 1, tzinfo=UTC),
        "scope": "demo",
        "selector": r.selector(),
        "applicable": True,
        "spent": 1,
    }
    assert inspect_shadow(**args)["eligible"]
    for change in (
        {"revoked": frozenset({r.selector()})},
        {"revoked": frozenset({digest(asdict(r))})},
        {"scope": "other"},
        {"selector": "bad"},
        {"key": bytes(32)},
        {"registry": None},
        {"spent": 3},
        {"applicable": False},
        {"rows": rows[:-1]},
        {"now": datetime(2026, 1, 1, tzinfo=UTC)},
        {"registry": replace(reg, record=replace(r, prompt="changed"))},
    ):
        assert inspect_shadow(**(args | change))["status"] == "UNCALIBRATED"


def test_tail_against_exact_binomial():
    from decimal import Decimal, localcontext

    with localcontext() as ctx:
        ctx.prec = 110
        for alpha in (0.05, 1e-24, 1e-70):
            for m, k in ((10, 0), (30, 3), (100, 20)):
                u = Decimal(upper(k, m, alpha))
                tail = sum(
                    math.comb(m, j) * u**j * (1 - u) ** (m - j) for j in range(k + 1)
                )
                assert abs(tail / Decimal(alpha) - 1) < Decimal("1e-6")
