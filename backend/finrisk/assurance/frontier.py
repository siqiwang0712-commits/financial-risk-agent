"""Research only. Expected flows over observable transcripts, never a grant."""

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    weight: float
    truth: int
    observations: tuple[int, ...]  # -1 denotes a paid failure


def paired_cost(p: float, overlap: float, epsilon: float, coverage: float, fees=(1, 2)):
    """Minimum expected spend, or infinity if positive coverage is infeasible."""
    if not (
        0 <= overlap <= p < 0.5
        and 0 <= epsilon <= 1
        and 0 <= coverage <= 1
        and len(fees) == 2
        and all(math.isfinite(c) and c > 0 for c in fees)
    ):
        raise ValueError("invalid paired experiment")
    low, high = sorted(fees)
    if not coverage or epsilon >= p:
        return low * coverage
    disagreement = 2 * (p - overlap)
    discarded = coverage * (p - epsilon) / (0.5 - p)
    if (
        not disagreement
        or overlap > epsilon * (1 - disagreement)
        or coverage + discarded > 1
    ):
        return math.inf
    return low * (coverage + discarded) + high * discarded / disagreement


def frontier(
    worlds: tuple[Scenario, ...],
    fees: tuple[int, ...],
    budget: float,
    epsilon: float,
    *,
    paths: tuple[tuple[int, ...], ...],
    depth: int,
    rule: str = "exact",
    review_fee: int = 1,
    review_floor: float = 0,
    limit: int = 20000,
):
    """Optimize coverage. A review is an external referral, excluded from issue mass."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix

    n = len(fees)
    if not (
        0 < n <= 256
        and 0 < len(worlds) <= 8192
        and 0 <= epsilon <= 1
        and math.isfinite(budget)
        and budget >= 0
        and type(depth) is int
        and 0 <= depth <= min(n, 16)
        and rule in ("exact", "information", "static", "gain")
        and 0 <= review_floor <= 1
        and type(limit) is int
        and 0 < limit <= 50000
        and all(type(c) is int and 0 < c <= 10**6 for c in (*fees, review_fee))
        and 0 < len(paths) <= 1024
        and all(
            0 < len(path) <= n and all(type(i) is int and 0 <= i < n for i in path)
            for path in paths
        )
        and all(
            math.isfinite(w.weight)
            and w.weight > 0
            and w.truth in (0, 1)
            and len(w.observations) == n
            and all(x in (-1, 0, 1) for x in w.observations)
            for w in worlds
        )
        and math.isclose(math.fsum(w.weight for w in worlds), 1, rel_tol=1e-12)
    ):
        raise ValueError("invalid planning problem")
    rows, cols, values = [], [], []
    actions: list[tuple[tuple[tuple[int, int], ...], str, int, float, int, int]] = []
    queue: list[
        tuple[tuple[tuple[int, int], ...], Sequence[Scenario], int | None, float]
    ]
    queue = [((), worlds, None, 1.0)]

    def stats(group):
        mass = math.fsum(w.weight for w in group)
        prob = math.fsum(w.weight for w in group if w.truth) / mass
        return mass, prob

    def entropy(p):
        return -sum(x * math.log(x) for x in (p, 1 - p) if x > 0)

    for node, (history, group, parent, transition) in enumerate(queue):

        def coefficient(col, value, row=node):
            rows.append(row)
            cols.append(col)
            values.append(value)

        def add(action, cost=0, error=0, issue=0, review=0, h=history, put=coefficient):
            if len(actions) >= limit:
                raise ValueError("action limit")
            put(len(actions), 1)
            actions.append((h, action, cost, error, issue, review))

        if parent is not None:
            coefficient(parent, -transition)
        mass, prob = stats(group)
        add("reject")
        add("review", review_fee, review=1)
        seen = dict(history)
        if any(all(seen.get(i, -1) != -1 for i in path) for path in paths):
            add(f"issue:{int(prob > 0.5)}", error=min(prob, 1 - prob), issue=1)
        if len(history) == depth:
            continue
        choices = []
        for i, cost in enumerate(fees):
            if i in seen:
                continue
            children = defaultdict(list)
            for w in group:
                children[w.observations[i]].append(w)
            parts = [(g, *stats(g)) for g in children.values()]
            if rule == "information":
                score = (
                    entropy(prob) - sum(m * entropy(p) / mass for _, m, p in parts)
                ) / cost
            elif rule == "gain":
                score = (
                    min(prob, 1 - prob)
                    - sum(m * min(p, 1 - p) / mass for _, m, p in parts)
                ) / cost
            else:
                score = -cost
            choices.append((score, -i, parts))
        for _, neg, parts in choices if rule == "exact" else [max(choices)]:
            i = -neg
            parent_id = len(actions)
            add(f"query:{i}", fees[i])
            for g, m, _ in parts:
                if len(queue) >= limit:
                    raise ValueError("history limit")
                queue.append(
                    ((*history, (i, g[0].observations[i])), g, parent_id, m / mass)
                )
    a = coo_matrix((values, (rows, cols)), shape=(len(queue), len(actions))).tocsr()
    b = np.zeros(len(queue))
    b[0] = 1
    cost, error, q, review = np.array([x[2:] for x in actions], dtype=float).T
    inequalities = np.array([cost, error - epsilon * q, -review])
    bounds = np.array([budget, 0, -review_floor])
    result = linprog(
        -q,
        A_ub=inequalities,
        b_ub=bounds,
        A_eq=a,
        b_eq=b,
        method="highs",
        options={"time_limit": 10.0},
    )
    if not result.success:
        raise ValueError("infeasible or unresolved flow")
    x = result.x
    coverage = float(q @ x)
    risk = float(error @ x) / coverage if coverage > 1e-9 else None
    if (
        not np.isfinite(x).all()
        or np.max(abs(a @ x - b)) > 1e-7
        or min(x) < -1e-8
        or np.max(inequalities @ x - bounds) > 1e-7
        or (risk is not None and risk > epsilon + 1e-7)
    ):
        raise ArithmeticError("unresolved constraints")
    return {
        "mode": "RESEARCH_ONLY",
        "rule": rule,
        "coverage": coverage,
        "risk": risk,
        "cost": float(cost @ x),
        "review": float(review @ x),
        "states": len(queue),
        "flow": [
            (h, act, float(v))
            for (h, act, *_), v in zip(actions, x, strict=True)
            if v > 0
        ],
    }
