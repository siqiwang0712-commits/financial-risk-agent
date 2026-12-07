"""Development diagnostics. No changes to frozen studies."""

import hashlib
import json
from itertools import product
from pathlib import Path

from finrisk.assurance.race import (
    Scenario,
    estimate_pair,
    evaluate,
    fit_laws,
    robust_pair,
    solve,
)

from research.robust.oracle import oracle
from research.v050.core import OOF, sha

HERE = Path(__file__).parent


def pair(p, t):
    return tuple(
        Scenario(w / 2, y, (y ^ i, y ^ j))
        for y, i, j in product(range(2), repeat=3)
        if (w := ((1 - 2 * p + t, p - t), (p - t, t))[i][j]) > 0
    )


def parity(n, even):
    law = []
    for y in range(2):
        for bits in product(range(2), repeat=n):
            mass = (
                0.6 * (not any(bits))
                + 0.4 * (2 * (sum(bits) % 2 == 0) if even else 1) / 2**n
            )
            if mass:
                law.append(Scenario(mass / 2, y, tuple(y ^ b for b in bits)))
    return tuple(law)


def check():
    gaps = []
    impossible = 0
    for p, (a, b), e, q in product(
        (0, 0.2, 0.4),
        ((0, 0), (0, 0.2), (0.1, 0.5), (1, 1)),
        (0, 0.1, 0.2, 0.45),
        (0, 0.5, 0.8, 1),
    ):
        L, U = round(p * a, 5), round(p * b, 5)
        fees = (2, 1)
        exact = robust_pair(p, L, U, e, q, fees)
        normal = oracle(p, L, U, e, q, fees)
        seq = solve((pair(p, L), pair(p, U)), fees, e, target=q, depth=2)
        assert (exact is None) == (normal is None) == (seq is None), (p, L, U, e, q)
        if exact is None:
            impossible += 1
        else:
            gap = max(
                abs(cost - float(exact[0]))
                for cost in (normal, *(s[2] for s in seq.laws))
            )
            assert gap < 1e-7
            gaps.append(gap)
    return {"feasible": len(gaps), "infeasible": impossible, "max_gap": max(gaps)}


def data():
    groups = json.loads(OOF.read_bytes())["candidates"]
    dev = []
    test = []
    for rows in zip(*groups.values(), strict=True):
        assert len({(r["cik"], r["label"], r["observation_id"]) for r in rows}) == 1
        bucket = int(hashlib.sha256(rows[0]["cik"].encode()).hexdigest(), 16) % 3
        (dev if bucket else test).append(
            (rows[0]["label"], tuple(int(r["score"] >= 0.5) for r in rows))
        )
    laws = fit_laws(dev, seed=713, replicates=12)
    held = fit_laws(test, seed=0, replicates=0)[0]
    fees = (1, 2, 1, 2)
    import math

    def mi(i):
        return (
            sum(
                w.weight
                * math.log(
                    sum(
                        v.weight
                        for v in laws[0]
                        if v.truth == w.truth and v.observations[i] == w.observations[i]
                    )
                    / (
                        sum(v.weight for v in laws[0] if v.truth == w.truth)
                        * sum(
                            v.weight
                            for v in laws[0]
                            if v.observations[i] == w.observations[i]
                        )
                    )
                )
                for w in laws[0]
            )
            / fees[i]
        )

    order = tuple(sorted(range(4), key=mi, reverse=True))
    results = []
    for eps, b in product((0.1, 0.2, 0.3), (0.5, 1, 2)):
        for method, train, rank in [
            ("static MI/fee", laws[:1], order),
            ("nominal", laws[:1], None),
            ("restricted", laws, order),
            ("RACE", laws, None),
            ("hindsight", (held,), None),
        ]:
            plan = solve(train, fees, eps, depth=3, budget=b, order=rank)
            q, m, c = evaluate(plan.policy, held, fees)
            results.append(
                {
                    "method": method,
                    "epsilon": eps,
                    "budget": b,
                    "coverage": q,
                    "error_mass": m,
                    "risk": m / q if q else None,
                    "cost": c,
                    "states": plan.states,
                    "residual": plan.residual,
                    "valid": q > 0 and m <= eps * q + 1e-8 and c <= b + 1e-8,
                }
            )
    return {
        "oof": sha(OOF),
        "train": len(dev),
        "exposed_test": len(test),
        "order": order,
        "results": results,
    }


def calibration():
    from scipy.stats import binom

    results = []
    for n, t in product((50, 200, 1000, 5000), (0.02, 0.04, 0.08)):
        misses = success = bad = 0.0
        for k in range(n + 1):
            w = float(binom.pmf(k, n, t))
            if w == 0:
                continue
            try:
                l, u = estimate_pair(k, n, 0.2, 0.05)
            except ValueError:
                misses += w
                continue
            misses += w * (not l <= t <= u)
            opt = robust_pair(0.2, l, u, 0.1, 0.5)
            if opt:
                _, x, z = map(float, opt)
                q = x + (0.6 + 2 * t) * z
                success += w
                bad += w * (q < 0.5 - 1e-10 or 0.2 * x + t * z > 0.1 * q + 1e-10)
        assert bad <= misses + 1e-9 and misses <= 0.05 + 1e-9
        results.append(
            {"n": n, "t": t, "miss": misses, "feasible": success, "unsafe": bad}
        )
    return results


if __name__ == "__main__":
    output = {
        "grid": check(),
        "parity": [
            solve((parity(3, b),), (1, 1, 1), 0, depth=3, budget=3).coverage
            for b in (True, False)
        ],
        "development": data(),
        "paired_iid": calibration(),
    }
    (HERE / "results.json").write_text(
        json.dumps(output, indent=2, allow_nan=False) + "\n"
    )
