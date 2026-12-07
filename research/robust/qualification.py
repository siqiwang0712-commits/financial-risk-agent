"""Unfrozen design calculations and custodian-side exclusion checks."""

import math
import re

from scipy.stats import binom


def gate(development, calibration, evaluation, *, exclusion_verified):
    if exclusion_verified is not True or not all(
        (development, calibration, evaluation)
    ):
        raise ValueError("missing cohort evidence")
    seen = set()
    for pool in (development, calibration, evaluation):
        for cik in pool:
            if not re.fullmatch("[0-9]{10}", cik) or not int(cik) or cik in seen:
                raise ValueError("invalid or repeated company")
            seen.add(cik)


def power(n, k, coverage=0.6, error=0.01):
    """Paid attempts fixed at two, hard cap three, allowed mean 2.5."""
    import numpy as np

    alpha = 0.05 / (3 * k)
    radius = math.sqrt(-math.log(alpha) / (2 * n))
    if 2 + 3 * radius > 2.5:
        return 0.0
    m = np.arange(math.ceil((0.4 + radius) * n), n + 1)
    # largest integer x with CDF under null <= alpha, including equality
    x = binom.ppf(alpha, m, 0.05)
    x -= binom.cdf(x, m, 0.05) > alpha
    return float(binom.pmf(m, n, coverage) @ binom.cdf(x, m, error))


if __name__ == "__main__":
    for k in (1, 4):
        print(
            k,
            math.ceil(math.log(0.05 / (3 * k)) / math.log(0.95)),
            [(n, round(power(n, k), 5)) for n in (100, 250, 500, 1000)],
        )
