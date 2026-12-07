import random
from dataclasses import asdict, replace
from fractions import Fraction
from itertools import combinations, product
from math import comb

import pytest
from finrisk.assurance.acquisition import METHODS, AcquisitionPlanner, World
from finrisk.assurance.domain import EvidenceDependency
from finrisk.assurance.evidence_graph import EvidenceGraph, Node
from finrisk.assurance.risk_control import Row, Study, calibrate, digest, replay, upper
from scipy.stats import binom

from research.v050.occupancy import value
from scripts.preview_identity import check


def test_identity():
    check()


def test_cp():
    assert upper(0, 0, 0.05) is None
    assert upper(0, 59, 0.05) == pytest.approx(1 - 0.05 ** (1 / 59))
    assert upper(0, 10**12, 1e-20) > 0
    for m in range(1, 45):
        for x in range(m):
            assert binom.cdf(x, m, upper(x, m, 0.0125)) == pytest.approx(
                0.0125, abs=1e-12
            )
        assert upper(m, m, 0.01) == 1
    for args in [(-1, 0, 0.1), (1, 0, 0.1), (True, 1, 0.1), (0, 3, 0), (2, 4, 1)]:
        with pytest.raises(ValueError):
            upper(*args)


def test_calibration():
    st = Study("US/2026", "custodian", (digest(1), digest(2)), 0.05, 0.05, True, True)
    rows = [Row(str(i), True, (True, None)) for i in range(100)]
    pins = {
        "trusted_design": digest(asdict(st)),
        "trusted_data": digest([asdict(r) for r in rows]),
    }
    result = calibrate(st, rows, **pins)
    assert result["selected"] == digest(1) and result["scores"][1]["risk"] is None
    assert replay(result, st, rows, **pins)
    assert not replay(dict(result, mode="LIVE"), st, rows, **pins)
    assert not replay(result, st, rows[:-1], **pins)
    for other in [
        replace(st, scope=""),
        replace(st, policies=(digest(2),) * 2),
        replace(st, development_ids=("8",)),
        replace(st, iid_attested=False),
        replace(st, epsilon=0.1),
    ]:
        with pytest.raises(ValueError):
            calibrate(other, rows, **pins)
    for bad in [
        [],
        rows * 2,
        [replace(rows[0], outcome=1)],
        [replace(rows[0], decisions=(1, False))],
    ]:
        with pytest.raises(ValueError):
            calibrate(st, bad, **pins)


def graph():
    a = Node("a", "raw", "SEC", "file", "2025-01-01T00:00:00Z", "1")
    b = replace(a, key="b")
    c = replace(
        a, key="c", kind="any", provider="local", source="derived", parents=("a", "b")
    )
    return a, b, c


def test_graph():
    a, b, c = graph()
    g = EvidenceGraph((c, b, a))
    assert "c" in g.active({"a"}) and not g.active(g.group("provider", "SEC"))
    actions = {"a": (2, {"a"}), "b": (3, {"b"}), "file": (4, g.group("source", "file"))}

    def gate(s):
        return "c" in s

    assert g.minimum(actions, gate) == (4, ("file",), False)
    assert g.minimum(actions, gate, support=True) == (2, ("a",), True)
    assert not EvidenceGraph(
        (a, replace(b, valid=False), replace(c, kind="all"))
    ).active() - {"a"}
    deps = [EvidenceDependency("1", ("c",), "liquidity", 90.0, verified=True)]
    assert g.proposal(deps) != g.proposal(deps, {"a", "b"})
    with pytest.raises(ValueError):
        g.proposal([replace(deps[0], evidence_ids=("x",))])
    for nodes in [
        (a, a),
        (a, c),
        (a, b, replace(c, parents=("c",))),
        (replace(a, timestamp="2024-01-01"),),
    ]:
        with pytest.raises(ValueError):
            EvidenceGraph(nodes)
    for f in [
        lambda: g.active({"x"}),
        lambda: g.group("provider", "X"),
        lambda: g.group("other", "SEC"),
        lambda: g.minimum({"x": (-1, {"a"})}, gate),
    ]:
        with pytest.raises(ValueError):
            f()


def test_occupancy():
    for n in range(1, 8):
        for k in range(1, min(4, n) + 1):
            for cuts in combinations(range(1, n), k - 1):
                sizes = tuple(y - x for x, y in zip((0,) + cuts, cuts + (n,)))
                urn = [i for i, s in enumerate(sizes) for _ in range(s)]
                for b in range(n + 1):
                    for r in range(1, k + 1):
                        exact = sum(
                            len(set(sample) & set(ok)) >= r
                            for sample in combinations(urn, b)
                            for j in range(k + 1)
                            for ok in combinations(range(k), j)
                        )
                        hidden, aware = value(sizes, b, r, Fraction(1, 2))
                        assert exact == hidden * comb(n, b) * 2**k
                        assert (
                            aware
                            >= hidden
                            >= value(
                                (n - k + 1,) + (1,) * (k - 1), b, r, Fraction(1, 2)
                            )[0]
                        )


def test_planning():
    p = AcquisitionPlanner(
        (1, 1, 1),
        ({0, 1}, {2}),
        (World(99, (1, 1, 0), False), World(1, (1, 1, 1), True)),
    )
    assert p.solve(2, 2).coverage == 1
    assert p.solve(2, 2, "greedy").coverage == 0.01
    assert p.solve(2, 2, penalty=1).action is None
    for m in METHODS:
        assert p.solve(2, 2, m).cost <= 2
    for h in [((1, 1), (1, 1)), ((0, 0),), ((4, 0),)]:
        with pytest.raises(ValueError):
            p.solve(2, 2, history=h)
    with pytest.raises(ValueError):
        p.solve(0, 1, history=((1, 1),))
    with pytest.raises(TimeoutError):
        p.solve(2, 2, timeout=1e-12)
    with pytest.raises(ValueError):
        p.solve(-1, 1)
    with pytest.raises(ValueError):
        AcquisitionPlanner((0,), ({0},), ())
    assert (
        AcquisitionPlanner((1, 1), ({1},), (World(1, (-1, 1), True),))
        .solve(2, 2, history=((0, -1),))
        .action
        == 1
    )


def test_random_independent_recursion():
    rng = random.Random(9)

    def brute(rows, available, live, b):
        if {0, 1} <= live or 2 in live:
            return sum(w.weight for w in rows)
        if not rows or not b:
            return 0
        return max(
            [0]
            + [
                sum(
                    brute(
                        [w for w in rows if w.answers[i] == x],
                        available - {i},
                        live | ({i} if x else set()),
                        b - 1,
                    )
                    for x in (0, 1)
                )
                for i in available
            ]
        )

    for _ in range(40):
        rows = tuple(
            World(rng.randint(1, 30), x, False) for x in product((0, 1), repeat=3)
        )
        p = AcquisitionPlanner((1, 1, 1), ({0, 1}, {2}), rows)
        for b in range(4):
            assert p.solve(b, b).coverage == pytest.approx(
                brute(rows, {0, 1, 2}, set(), b) / sum(w.weight for w in rows)
            )


def test_heldout_identity():
    from finrisk.assurance.sdk import validate_selected

    a = Study("scope", "A", (digest(1), digest(2)), 0.1, 0.05, True, True)
    rows = [Row(str(i), True, (True, None)) for i in range(100)]
    b = replace(
        a,
        source="B",
        policies=(digest(1),),
        development_ids=tuple(r.company for r in rows),
    )
    hold = [Row("h" + str(i), True, (True,)) for i in range(100)]
    pins = {
        "trusted_design": digest(asdict(a)),
        "trusted_data": digest([asdict(r) for r in rows]),
    }
    chosen = calibrate(a, rows, **pins)
    args = dict(
        validation_design=digest(asdict(b)),
        validation_data=digest([asdict(r) for r in hold]),
        **pins,
    )
    assert validate_selected(chosen, a, rows, hold, validation_study=b, **args)[
        "selected"
    ] == digest(1)
    for bad in [
        replace(b, source="A"),
        replace(b, development_ids=()),
        replace(b, epsilon=0.2),
    ]:
        with pytest.raises(ValueError):
            validate_selected(chosen, a, rows, hold, validation_study=bad, **args)
    with pytest.raises(ValueError):
        validate_selected({}, a, rows, hold, validation_study=b, **args)
    with pytest.raises(ValueError):
        calibrate(replace(a, delta=1.5), rows, **pins)


def test_joint_selection():
    from finrisk.assurance.risk_control import BudgetDesign, qualify_budget

    st = Study("S", "custodian", (digest(1), digest(2)), 0.1, 0.05, True, True)
    d = BudgetDesign(st, 10, 5, 0.5)
    rows = [Row(str(i), True, (True, True if i < 90 else None)) for i in range(100)]
    fees = [(9, 1)] * 100

    def evaluate(design, fees):
        return qualify_budget(
            design,
            rows,
            fees,
            trusted_design=digest(asdict(design)),
            trusted_data=digest([[asdict(r) for r in rows], fees]),
        )

    assert evaluate(d, fees)["selected"] == digest(2)
    assert evaluate(replace(d, minimum_coverage=0.99), fees)["selected"] is None
    with pytest.raises(ValueError):
        evaluate(d, [(1, 12)] * 100)
