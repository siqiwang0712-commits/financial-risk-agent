"""Exposed reference diagnostics, kept separate from forward outcomes."""

import json
from collections import defaultdict

from .bench import CORPUS, build, score


def slices():
    tasks, gold, baseline = build()
    obs = json.loads(CORPUS.read_bytes())
    sizes = sorted(
        s["facts"]["total_assets"]
        for s in obs
        if s["facts"].get("total_assets") is not None
    )
    median = sizes[len(sizes) // 2]
    meta = {s["observation_id"]: s["facts"] for s in obs}
    groups = defaultdict(list)
    for task, row in zip(tasks, baseline, strict=True):
        facts = meta[task["id"].split("/")[0]]
        assets = facts.get("total_assets")
        for key in ("year", "sector", "company_split", "time_split"):
            groups[f"{key}:{task[key]}"].append(row)
        size = "missing" if assets is None else "large" if assets >= median else "small"
        groups["assets:" + size].append(row)
        groups["missing:" + str(sum(x is None for x in facts.values()))].append(row)
    return {
        "median_assets": median,
        "groups": {
            k: score({r["id"]: gold[r["id"]] for r in rows}, rows)
            for k, rows in groups.items()
        },
    }


if __name__ == "__main__":
    print(json.dumps(slices(), sort_keys=True, indent=2))
