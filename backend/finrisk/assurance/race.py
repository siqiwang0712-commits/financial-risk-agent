"""Research-only global ambiguity over finite laws. No decision authority."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from time import monotonic

from .frontier import Scenario

History = tuple[tuple[int, int], ...]
REJECT, ZERO, ONE = -1, -2, -3


def robust_pair(p, lower, upper, epsilon, q, fees=(1, 2)):
    """Exact rational arithmetic on decimal input. None denotes infeasibility."""
    p, L, U, e, q = (Fraction(str(x)) for x in (p, lower, upper, epsilon, q))
    l, h = sorted(Fraction(str(x)) for x in fees)
    if not (
        0 <= L <= U <= p < Fraction(1, 2) and 0 <= e <= 1 and 0 <= q <= 1 and l > 0
    ):
        raise ValueError("invalid paired inputs")
    a = 1 - 2 * p + 2 * L
    b = 1 - 2 * p + 2 * U
    if not q or e >= p:
        return l * q, q, Fraction(0)
    if U > e * b:
        return None
    z = q * (p - e) / ((p - e) * a + e * b - U)
    x = q - a * z
    return (l * (x + z) + h * z, x, z) if x + z <= 1 else None


@dataclass(frozen=True)
class Plan:
    # Negative actions denote stopping. Query indices are nonnegative.
    policy: dict[History, tuple[tuple[int, float], ...]]
    coverage: float
    laws: tuple[tuple[float, float, float], ...]  # issued, mistake mass, cost
    residual: float
    states: int
    restricted: bool


def solve(
    laws: tuple[tuple[Scenario, ...], ...],
    fees: tuple[int, ...],
    epsilon: float,
    *,
    depth: int,
    budget: float | None = None,
    target: float | None = None,
    order: tuple[int, ...] | None = None,
    paths: tuple[tuple[int, ...], ...] | None = None,
    limit: int = 12000,
    seconds: float = 10.0,
) -> Plan | None:
    """Minimize worst cost at target or maximize worst coverage at budget."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix

    n = len(fees)
    if not (
        0 < n <= 256
        and all(type(c) is int and 0 < c <= 10000 for c in fees)
        and type(depth) is int
        and 0 <= depth <= min(n, 16)
        and 0 <= epsilon <= 1
        and 0 < len(laws) <= 64
        and sum(map(len, laws)) <= 32768
        and (
            order is None
            or all(type(i) is int for i in order)
            and sorted(order) == list(range(n))
        )
        and (
            paths is None
            or (
                0 < len(paths) <= 256
                and all(
                    0 < len(path) <= n
                    and all(type(i) is int and 0 <= i < n for i in path)
                    for path in paths
                )
            )
        )
        and type(limit) is int
        and 1 <= limit <= 30000
        and 0 < seconds <= 120
        and (
            (budget is None and target is not None and 0 <= target <= 1)
            or (target is None and budget is not None and 0 <= budget <= 10**8)
        )
    ):
        raise ValueError("invalid optimization inputs")
    deadline = monotonic() + seconds
    support = set()
    for law in laws:
        if not math.isclose(math.fsum(w.weight for w in law), 1, rel_tol=1e-12):
            raise ValueError("invalid probability total")
        for w in law:
            if not (
                w.weight > 0
                and w.truth in (0, 1)
                and len(w.observations) == n
                and all(v in (-1, 0, 1) for v in w.observations)
            ):
                raise ValueError("invalid scenario")
            support.add(w.observations)
    # Row h enforces sum_a r(h,a) = r(parent,query), with no chance factors.
    queue = [((), None, tuple(sorted(support)))]
    edges = []
    entries = []
    groups = {}
    for row, (hist, parent, worlds) in enumerate(queue):
        if monotonic() > deadline:
            raise TimeoutError("tree deadline")
        if parent is not None:
            entries.append((row, parent, -1))
        seen = dict(hist)
        actions = [REJECT]
        if (paths is None and any(v >= 0 for v in seen.values())) or (
            paths and any(all(seen.get(i, -1) >= 0 for i in path) for path in paths)
        ):
            actions.extend((ZERO, ONE))
        if len(hist) < depth:
            actions.extend(
                [order[len(hist)]]
                if order is not None
                else [i for i in range(n) if i not in seen]
            )
        groups[hist] = range(len(edges), len(edges) + len(actions))
        for act in actions:
            col = len(edges)
            if col >= limit or len(laws) * (col + 1) > 400000:
                raise ValueError("sequence limit")
            entries.append((row, col, 1))
            edges.append((hist, act))
            if act >= 0:
                parts = defaultdict(list)
                for bits in worlds:
                    parts[bits[act]].append(bits)
                for value, subset in parts.items():
                    queue.append(((*hist, (act, value)), col, tuple(subset)))
    m = len(edges)
    coefficients = np.zeros((len(laws), 3, m + 1))
    for j, law in enumerate(laws):
        for w in law:
            pending = [()]
            while pending:
                if monotonic() > deadline:
                    raise TimeoutError("coefficient deadline")
                h0 = pending.pop()
                for i in groups[h0]:
                    act = edges[i][1]
                    if act >= 0:
                        coefficients[j, 2, i] += w.weight * fees[act]
                        pending.append((*h0, (act, w.observations[act])))
                    elif act != REJECT:
                        coefficients[j, 0, i] += w.weight
                        coefficients[j, 1, i] += w.weight * ((act == ONE) != w.truth)
    unit = np.zeros(m + 1)
    unit[-1] = 1
    A = []
    b = []
    for q, err, cost in coefficients:
        A.extend(
            [
                err - epsilon * q,
                unit - q if target is None else -q,
                cost - unit if budget is None else cost,
            ]
        )
        b.extend([0, 0 if target is None else -target, 0 if budget is None else budget])
    r, c, v = zip(*entries, strict=True)
    eq = coo_matrix((v, (r, c)), shape=(len(queue), m + 1)).tocsr()
    rhs = np.zeros(len(queue))
    rhs[0] = 1
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("optimization deadline")
    result = linprog(
        unit if budget is None else -unit,
        A_ub=A,
        b_ub=b,
        A_eq=eq,
        b_eq=rhs,
        options={
            "time_limit": remaining,
            "primal_feasibility_tolerance": 1e-9,
            "dual_feasibility_tolerance": 1e-9,
        },
    )
    if result.status == 2:
        return None
    if result.status == 1 or monotonic() > deadline:
        raise TimeoutError("LP deadline")
    if not result.success or not np.isfinite(result.x).all():
        raise ArithmeticError("unresolved LP")
    x = result.x
    residual = max(
        float(np.max(abs(eq @ x - rhs))),
        float(np.max(np.asarray(A) @ x - b)),
        float(-min(x)),
    )
    if residual > 1e-7:
        raise ArithmeticError("inaccurate LP")
    policy = {}
    for hist, idx in groups.items():
        mass = sum(max(x[i], 0) for i in idx)
        policy[hist] = (
            tuple((edges[i][1], float(x[i] / mass)) for i in idx if x[i] > 0)
            if mass
            else ((REJECT, 1.0),)
        )
    scores = tuple(evaluate(policy, law, fees) for law in laws)
    for issued, errors, spent in scores:
        if (
            issued + 1e-7 < (target if target is not None else x[-1])
            or errors > epsilon * issued + 1e-9
            or spent > (budget if budget is not None else x[-1]) + 1e-7
            or (issued > 0 and errors / issued > epsilon + 1e-7)
        ):
            raise ArithmeticError("policy replay failed")
    return Plan(
        policy,
        min(s[0] for s in scores),
        scores,
        residual,
        len(queue),
        order is not None,
    )


def evaluate(policy, law, fees):
    """Replay against any law. Unseen transcripts stop without issuing."""
    issued = errors = spent = 0.0
    for w in law:
        stack = [((), w.weight)]
        while stack:
            hist, mass = stack.pop()
            for act, prob in policy.get(hist, ((REJECT, 1.0),)):
                weight = mass * prob
                if act >= 0:
                    spent += weight * fees[act]
                    stack.append(((*hist, (act, w.observations[act])), weight))
                elif act != REJECT:
                    issued += weight
                    errors += weight * ((act == ONE) != w.truth)
    return issued, errors, spent


def execute(plan: Plan, fees: tuple[int, ...], read, *, cap: int, rng):
    """Execute trusted plans with an optional hard cap, which may reduce coverage."""
    if (
        type(cap) is not int
        or cap < 0
        or any(type(c) is not int or c <= 0 for c in fees)
    ):
        raise ValueError("invalid cap or fees")
    hist = ()
    cost = 0
    while True:
        options = plan.policy.get(hist, ((REJECT, 1.0),))
        act = rng.choices([a for a, _ in options], weights=[p for _, p in options])[0]
        if act >= len(fees) or act in dict(hist):
            raise ValueError("invalid plan action")
        if act < 0 or cost + fees[act] > cap:
            return {
                "mode": "RESEARCH_ONLY",
                "trace": hist,
                "cost": cost,
                "prediction": int(act == ONE) if act in (ZERO, ONE) else None,
            }
        cost += fees[act]
        try:
            v = read(act)
        except (OSError, TimeoutError):
            v = -1
        if type(v) is not int or v not in (-1, 0, 1):
            v = -1
        hist = (*hist, (act, v))


def estimate_pair(common: int, n: int, p: float, delta: float):
    """Equal-tail exact interval for paired joint errors with known p."""
    from scipy.stats import beta

    if not (
        type(n) is int
        and type(common) is int
        and 0 <= common <= n
        and n > 0
        and 0 < delta < 1
        and 0 <= p < 0.5
    ):
        raise ValueError("invalid paired calibration")
    lo = float(beta.ppf(delta / 2, common, n - common + 1)) if common else 0.0
    hi = float(beta.isf(delta / 2, common + 1, n - common)) if common < n else 1.0
    if not 0 <= lo <= min(hi, p):
        raise ValueError("incompatible marginal")
    return lo, min(p, hi)


def fit_laws(rows, *, seed: int, replicates: int):
    """Empirical law plus specified bootstrap sensitivity scenarios. No confidence claim."""
    import random
    from collections import Counter

    if not 1 <= len(rows) <= 32768 or not 0 <= replicates < 64:
        raise ValueError("invalid fit size")
    rng = random.Random(seed)

    def empirical(sample):
        return tuple(
            Scenario(n / len(sample), y, bits)
            for (y, bits), n in sorted(Counter(sample).items())
        )

    return (
        empirical(rows),
        *(empirical(rng.choices(rows, k=len(rows))) for _ in range(replicates)),
    )
