from collections import defaultdict
from fractions import Fraction
from math import comb


def value(sizes, b, r, p):
    n = sum(sizes)
    if (
        not sizes
        or min(sizes) < 1
        or not 0 <= b <= n
        or not 1 <= r <= len(sizes)
        or not 0 <= p <= 1
    ):
        raise ValueError("invalid partition")
    dp = {(0, 0): 1}
    for s in sizes:
        nxt = defaultdict(int)
        for (m, d), count in dp.items():
            for j in range(min(b - m, s) + 1):
                nxt[m + j, d + (j > 0)] += count * comb(s, j)
        dp = nxt

    def tail(d):
        return sum(comb(d, j) * p**j * (1 - p) ** (d - j) for j in range(r, d + 1))

    return sum(
        Fraction(count, comb(n, b)) * tail(d) for (m, d), count in dp.items() if m == b
    ), tail(min(b, len(sizes)))
