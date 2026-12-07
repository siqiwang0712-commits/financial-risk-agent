"""Finite-table research planner. All transitions are offline, never network calls."""

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import isfinite, log2
from random import Random
from time import monotonic

METHODS = (
    "random",
    "static",
    "greedy",
    "per_cost",
    "information",
    "dependency",
    "dp",
    "oracle",
)


@dataclass(frozen=True)
class World:
    weight: int
    answers: tuple[int, ...]  # -1 failed, 0 negative, 1 verified
    label: bool


@dataclass(frozen=True)
class Plan:
    value: float
    coverage: float
    cost: float
    action: int | None


class AcquisitionPlanner:
    def __init__(
        self,
        costs: tuple[int, ...],
        paths: tuple[frozenset[int], ...],
        worlds: tuple[World, ...],
    ):
        n = len(costs)
        if (
            not 1 <= n <= 16
            or not paths
            or len(paths) > 256
            or not 1 <= len(worlds) <= 4096
            or any(type(c) is not int or not 0 < c <= 10**9 for c in costs)
            or any(not p or not p <= set(range(n)) for p in paths)
            or any(
                type(w.weight) is not int
                or not 0 < w.weight <= 10**9
                or type(w.label) is not bool
                or len(w.answers) != n
                or any(type(x) is not int or x not in (-1, 0, 1) for x in w.answers)
                for w in worlds
            )
        ):
            raise ValueError("invalid finite experiment")
        self.costs = tuple(costs)
        self.paths = tuple(frozenset(p) for p in paths)
        self.worlds = tuple(worlds)

    def solve(
        self,
        budget: int,
        limit: int,
        method="dp",
        history=(),
        penalty=0.0,
        timeout=5.0,
        seed=0,
    ) -> Plan:
        """Budget and limit include purchases already recorded in history."""
        if (
            method not in METHODS
            or type(budget) is not int
            or budget < 0
            or type(limit) is not int
            or limit < 0
            or not isfinite(penalty)
            or not 0 <= penalty <= 1
            or not isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("invalid controls")
        end = monotonic() + timeout
        penalty = Fraction(str(penalty))
        n = len(self.costs)
        if (
            len(history) > limit
            or len(dict(history)) != len(history)
            or any(
                type(i) is not int
                or not 0 <= i < n
                or type(x) is not int
                or x not in (-1, 0, 1)
                for i, x in history
            )
        ):
            raise ValueError("invalid or duplicate observation")
        if sum(self.costs[i] for i, _ in history) > budget:
            raise ValueError("overspent")

        def mass(rows):
            return sum(w.weight for w in rows)

        def entropy(rows):
            q = sum(w.weight for w in rows if w.label) / mass(rows)
            return -sum(t * log2(t) for t in (q, 1 - q) if t)

        def visit(h):
            if monotonic() >= end:
                raise TimeoutError("planner deadline")
            rows = [w for w in self.worlds if all(w.answers[i] == x for i, x in h)]
            if not rows:
                raise ValueError("contradiction or unmodelled observation")
            seen = dict(h)
            live = {i for i, x in h if x == 1}
            done = any(p <= live for p in self.paths)
            stop = Plan(int(done), int(done), 0, None)
            if done or len(h) == limit:
                return stop
            left = budget - sum(self.costs[i] for i in seen)
            choices = [
                i for i, c in enumerate(self.costs) if c <= left and i not in seen
            ]
            if not choices:
                return stop
            total = mass(rows)

            def branches(i):
                return [
                    (Fraction(mass(sub), total), x, sub)
                    for x in (-1, 0, 1)
                    if (sub := [w for w in rows if w.answers[i] == x])
                ]

            def rank(i):
                cost = self.costs[i]
                if method == "static":
                    return (
                        sum(w.weight for w in self.worlds if w.answers[i] == 1) / cost
                    )
                if method == "information":
                    return (
                        entropy(rows) - sum(q * entropy(s) for q, _, s in branches(i))
                    ) / cost
                if method == "dependency":
                    return max(
                        (
                            sum(
                                w.weight
                                for w in rows
                                if all(w.answers[j] == 1 for j in p)
                            )
                            / sum(self.costs[j] for j in p - live)
                            for p in self.paths
                            if i in p
                            and len(p - live) <= limit - len(h)
                            and sum(self.costs[j] for j in p - live) <= left
                        ),
                        default=0,
                    )
                gain = sum(
                    w.weight
                    for w in rows
                    if w.answers[i] == 1 and any(p <= live | {i} for p in self.paths)
                )
                return gain / (cost if method == "per_cost" else 1)

            if method == "random":
                choices = [Random(repr((seed, h))).choice(choices)]
            elif method not in ("dp", "oracle"):
                choices = [max(choices, key=rank)]
            best = stop
            for i in choices:
                parts = [
                    (q, recurse(tuple(sorted((*h, (i, x)))))) for q, x, _ in branches(i)
                ]
                cost = self.costs[i] + sum(q * s.cost for q, s in parts)
                cov = sum(q * s.coverage for q, s in parts)
                candidate = Plan(cov - penalty * cost, cov, cost, i)
                if (candidate.value, -cost) > (best.value, -best.cost):
                    best = candidate
            return best

        cached = lru_cache(maxsize=50000)(visit)
        recurse = visit if method == "oracle" else cached
        try:
            result = recurse(tuple(sorted(history)))
            if monotonic() >= end:
                raise TimeoutError("planner deadline")
            return Plan(
                float(result.value),
                float(result.coverage),
                float(result.cost),
                result.action,
            )
        finally:
            if method != "oracle":
                cached.cache_clear()

    def trace(
        self,
        answers: tuple[int, ...],
        budget: int,
        limit: int,
        *,
        method="dp",
        timeout=5.0,
        penalty=0.0,
        seed=0,
    ):
        """Replay one supplied scenario. Only the chosen component is read at each step."""
        deadline = monotonic() + timeout
        history: tuple[tuple[int, int], ...] = ()
        log: list[dict] = []
        if len(answers) != len(self.costs):
            raise ValueError("answer schema mismatch")
        while True:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError("trace deadline")
            plan = self.solve(budget, limit, method, history, penalty, remaining, seed)
            i = plan.action
            if i is None:
                return log
            x = answers[i]
            log.append(
                {
                    "method": method,
                    "action": i,
                    "cost": self.costs[i],
                    "observed": x,
                    "expected_coverage": plan.coverage,
                    "expected_net": plan.value,
                }
            )
            history += ((i, x),)
