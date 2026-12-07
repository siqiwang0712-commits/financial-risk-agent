"""Local small-table scaling diagnostics. Timing and Python allocations are environment-specific."""

import json
import platform
import tracemalloc
from itertools import product
from time import perf_counter

from finrisk.assurance.acquisition import AcquisitionPlanner, World


def profile():
    runs = []
    for n in (4, 6, 8):
        paths = tuple(frozenset((i, i + 1)) for i in range(0, n, 2))
        worlds = tuple(
            World(1, x, any(all(x[i] for i in p) for p in paths))
            for x in product((0, 1), repeat=n)
        )
        model = AcquisitionPlanner((1,) * n, paths, worlds)
        for m in ("dependency", "information", "dp", "oracle"):
            tracemalloc.start()
            start = perf_counter()
            result = model.solve(3, 3, m, timeout=60)
            seconds = perf_counter() - start
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            runs.append(
                {
                    "tests": n,
                    "worlds": len(worlds),
                    "method": m,
                    "seconds": seconds,
                    "peak_python_bytes": peak,
                    "coverage": result.coverage,
                }
            )
    return {
        "python": platform.python_version(),
        "platform": platform.system(),
        "runs": runs,
    }


if __name__ == "__main__":
    print(json.dumps(profile(), indent=2))
