"""Replay numeric availability and one-input masking on the frozen FY2024 development set."""

import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from finrisk.screening import CHECKS, evaluate_checks

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "research/e4_statistical_audit/replication/features.json.gz"
)
MASKS = {
    "inventory": "quick_ratio",
    "capital_expenditure": "free_cash_flow",
}


def replay():
    data = SOURCE.read_bytes()
    records = json.loads(gzip.decompress(data))
    counts, masks = Counter(), {key: Counter() for key in MASKS}
    for record in records:
        current = record["current"]
        # Historical E4 uses a different debt definition. Do not reinterpret it.
        values = {
            k: v
            for k, v in current.items()
            if k not in ("short_term_debt", "long_term_debt")
        }
        checks = evaluate_checks(values)
        counts.update(row["basis"] for row in checks)
        for q in checks:
            if q["basis"] == "exact":
                stored = record["metrics"].get(q["metric"])
                counts["exact_errors"] += int(
                    stored is None
                    or not math.isclose(q["value"], stored, rel_tol=1e-12)
                )
            elif q["basis"] in ("upper", "lower"):
                counts[q["metric"] + "_bound"] += 1
            elif "if_above" in q:
                counts["conditional"] += 1
        counts["all_exact"] += all(row["basis"] == "exact" for row in checks)
        counts["at_least_one_answer"] += any(row["status"] != "open" for row in checks)
        for field, key in MASKS.items():
            actual = record["metrics"].get(key)
            if actual is None or values.get(field) is None:
                continue
            stats = masks[field]
            stats["eligible"] += 1
            rows = evaluate_checks({**values, field: None})
            row = next(r for r in rows if r["metric"] == key)
            if row["status"] == "open":
                stats["withheld"] += 1
                if row.get("if_above") == field:
                    stats["conditional"] += 1
                    exceeds = abs(values[field]) > row["crossing_usd"]
                    stats["conditional_errors"] += int(
                        exceeds != (actual < row["threshold"])
                    )
                continue
            stats["answered"] += 1
            # Independent oracle: the original stored metric, not a second run of the new kernel.
            stats["errors"] += int(
                row["basis"] != "upper"
                or actual > row["value"]
                or actual >= row["threshold"]
                or row["status"] != "alert"
            )
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "records": len(records),
        "questions": len(records) * len(CHECKS),
        "availability": dict(counts),
        "masked": {k: dict(v) for k, v in masks.items()},
    }


def main() -> int:
    result = replay()
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["availability"]["exact_errors"] or any(
        s.get("errors") or s.get("conditional_errors") or not s.get("answered")
        for s in result["masked"].values()
    ):
        raise SystemExit("Annual replay failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
