"""E5 planning only. This module cannot read a cohort or open an outcome path."""

from math import ceil, exp, log, sqrt


def sufficient_n(effect=0.05, alpha=0.05, beta=0.1):
    if not 0 < effect <= 1 or not 0 < alpha < 1 or not 0 < beta < 1:
        raise ValueError("invalid planning assumptions")
    # Range two. Allocate both type I and type II error across two comparisons.
    return ceil(2 * (sqrt(log(2 / alpha)) + sqrt(log(2 / beta))) ** 2 / effect**2)


def upper_tail_p(n, mean_gain):
    if type(n) is not int or n < 1 or not -1 <= mean_gain <= 1:
        raise ValueError("invalid summary")
    return exp(-n * max(0, mean_gain) ** 2 / 2)


def holm(p1, p2):
    if not 0 <= p1 <= 1 or not 0 <= p2 <= 1:
        raise ValueError("invalid p")
    first = min(1.0, 2 * min(p1, p2))
    second = max(first, p1, p2)
    return (first, second) if p1 <= p2 else (second, first)


if __name__ == "__main__":
    for d in [0.03, 0.05, 0.08, 0.1]:
        print(d, sufficient_n(d))
