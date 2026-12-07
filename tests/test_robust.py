from fractions import Fraction
from itertools import combinations
from random import Random

import pytest
from finrisk.assurance.race import estimate_pair, execute, fit_laws, robust_pair, solve

from research.finriskbench.interactive import baseline, episodes, play, report
from research.robust.run import check, pair, parity


def test_grid():
    stats = check()
    assert (stats["feasible"], stats["infeasible"]) == (135, 57)
    assert robust_pair(0.2, 0, 0.04, 0.1, 0.5)[0] == Fraction(41, 22)
    assert robust_pair(0.2, 0.04, 0.04, 0.1, 0.5)[0] == Fraction(41, 24)
    assert robust_pair(0.2, 0, 0.04, 0.1, 0.7) is None
    assert robust_pair(0.2, 0.04, 0.04, 0.1, 0.7)
    assert robust_pair(0.2, 0, 0, 0.1, 0.7)
    with pytest.raises(ValueError):
        robust_pair(0.2, 0.1, 0, 0.1, 0.5)


def test_higher_order():
    a, b = (parity(3, v) for v in (True, False))
    for i, j in combinations(range(3), 2):

        def project(worlds, i=i, j=j):
            from collections import Counter

            out = Counter()
            for w in worlds:
                out[w.truth, w.observations[i], w.observations[j]] += w.weight
            return out

        assert project(a) == pytest.approx(project(b))
    for law, depth, q in [(a, 3, 1), (a, 2, 0), (b, 3, 0)]:
        assert solve(
            (law,), (1, 1, 1), 0, depth=depth, budget=3
        ).coverage == pytest.approx(q)


def test_execution():
    plan = solve(
        (pair(0.2, 0),), (1, 2), 0, target=0.6, depth=2, paths=((0, 1),), order=(0, 1)
    )
    for cap, expected, spent in [(0, None, 0), (1, None, 1), (3, 1, 3)]:
        result = execute(plan, (1, 2), lambda _: 1, cap=cap, rng=Random(1))
        assert result["cost"] == spent and result["prediction"] == expected

    def missing(_):
        raise OSError()

    assert execute(plan, (1, 2), missing, cap=3, rng=Random(1))["prediction"] is None
    with pytest.raises(ValueError):
        solve((pair(0.2, 0),), (1, 2), 0, target=0.6, depth=2, limit=2)
    with pytest.raises(ValueError):
        solve((pair(0.2, 0),), (1, 2), 0, target=0.6, depth=2, order=(0, 0))
    with pytest.raises(ValueError):
        solve((pair(0.2, 0),), (1, 2), 0, target=0.6, depth=2, budget=3)


def test_learning():
    assert estimate_pair(0, 100, 0.2, 0.05)[1] == pytest.approx(1 - 0.025**0.01)
    with pytest.raises(ValueError):
        estimate_pair(100, 100, 0.2, 0.05)
    rows = [(0, (0,)), (1, (1,))]
    assert fit_laws(rows, seed=1, replicates=5) == fit_laws(rows, seed=1, replicates=5)
    with pytest.raises(ValueError):
        fit_laws([], seed=1, replicates=1)


def test_interactive():
    r = report(baseline)
    assert [v["issued"] for v in r.values()] == [87, 87, 43, 50]
    assert all(not v["wrong"] and not v["unsupported"] for v in r.values())
    for a in [
        {"query": "assets"},
        {"below_one": False, "cite": ["mirror"]},
        {"query": "unknown"},
    ]:
        with pytest.raises(ValueError):
            play(lambda _, a=a: a, next(episodes()))


def test_site():
    from pathlib import Path

    from research.robust.site import WEB, render

    assert render() == WEB.read_text()
    root = Path(__file__).resolve().parents[1]
    assert (root / "docs/assets/finrisk-guardian-logo.png").read_bytes() == (
        root / "frontend/components/guardian.png"
    ).read_bytes()


def test_exclusions_and_power():
    from research.robust.qualification import gate, power

    a, b, c = ([f"{i:010d}"] for i in (1, 2, 3))
    gate(a, b, c, exclusion_verified=True)
    with pytest.raises(ValueError):
        gate(a, b, b, exclusion_verified=True)
    with pytest.raises(ValueError):
        gate(a, b, c, exclusion_verified=False)
    assert power(500, 1) > power(500, 4) > 0


def test_statement_dates():
    import json

    from research.finriskbench.bench import CORPUS
    from research.robust.filings import crosscheck

    rows = json.loads(CORPUS.read_bytes())
    checks = [x for r in rows if (x := crosscheck(r))]
    assert sorted(x["status"] for x in checks) == [
        "DATE_MISMATCH",
        "TWO_TOTALS_MATCH",
        "TWO_TOTALS_MATCH",
    ]
    assert crosscheck({**rows[0], "cik": "0000000001"})["status"] == "IDENTITY_MISMATCH"
