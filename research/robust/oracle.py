"""Normal-form check. No imports from the planner or its reduction."""

from itertools import product


def oracle(p, L, U, e, q, fees):
    import numpy as np
    from scipy.optimize import linprog

    # After seeing each first bit: stop with one of 3 outputs or query
    # and use any one of 3**2 output maps. -1 is abstention.
    stops = (-1, 0, 1)
    choices = (*stops, *product(stops, repeat=2))
    cols = [[0.0] * 5]
    for first, left, right in product(range(2), choices, choices):
        cost = (
            fees[first]
            + fees[1 - first] * sum(isinstance(v, tuple) for v in (left, right)) / 2
        )
        col = [cost]
        for t in (L, U):
            issued = wrong = 0.0
            for y, i, j in product(range(2), repeat=3):
                w = ((1 - 2 * p + t, p - t), (p - t, t))[i][j] / 2
                obs = (y ^ i, y ^ j)
                act = (left, right)[obs[first]]
                if isinstance(act, tuple):
                    act = act[obs[1 - first]]
                if act != -1:
                    issued += w
                    wrong += w * (act != y)
            col.extend([-issued, wrong - e * issued])
        cols.append(col)
    assert len(cols) == 289
    m = np.array(cols).T
    res = linprog(
        m[0],
        A_ub=m[1:],
        b_ub=[-q, 0, -q, 0],
        A_eq=np.ones((1, len(cols))),
        b_eq=[1],
        options={"primal_feasibility_tolerance": 1e-9},
    )
    if res.status == 2:
        return None
    if not res.success:
        raise ArithmeticError(res.message)
    return float(res.fun)
