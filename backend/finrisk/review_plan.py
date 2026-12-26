"""Rank unresolved checks and merge shared evidence requests, without authorizing."""

from itertools import combinations

VERSION = "review-plan/v1"
BUDGET = 3


def schedule(checks, budget=BUDGET, *, scores=None):
    """Maximize checks covered, then partial progress, then minimize fields requested."""
    if type(budget) is not int or not 0 <= budget <= BUDGET:
        raise ValueError("Invalid review budget")
    needs = {
        q["rule"]: set(q["missing"])
        for q in checks
        if q["status"] == "open" and q["missing"]
    }
    fields = sorted(set().union(*needs.values()))
    if len(fields) > 32:
        raise ValueError("Unexpected screen size")

    def rank(group):
        selected = set(group)
        return (
            -sum(keys <= selected for keys in needs.values()),
            -sum(len(keys & selected) for keys in needs.values()),
            len(group),
            -sum((scores or {}).get(k, 0) for k in group),
            group,
        )

    selected = min(
        (g for n in range(budget + 1) for g in combinations(fields, n)),
        key=rank,
    )
    tasks = []
    remaining = set(selected)
    while remaining:
        field = min(remaining, key=lambda key: rank((key,)))
        remaining.remove(field)
        tasks.append(
            {
                "field": field,
                "checks": sorted(k for k, v in needs.items() if field in v),
            }
        )
        needs = {k: v - {field} for k, v in needs.items() if v - {field}}
    return tasks


def build(assessment, annual):
    screen = assessment["annual_screen"]
    checks = screen["checks"]
    blockers = assessment["assurance"]["diagnostics"]["authorization_blockers"]
    conflicts = sorted(set(annual["conflicting_facts"]))
    actions = schedule(checks)
    high = sorted(
        {
            s["rule_id"]
            for s in assessment["triggered_rules"]
            if s["severity"] in ("high", "critical")
        }
    )
    if conflicts:
        route = "CONFLICT"
    elif high:
        route = "RISK"
    elif actions or not annual["html_sha256"]:
        route = "EVIDENCE"
    elif assessment["final_decision"] != "PASS":
        route = "POLICY"
    else:
        route = "COMPLETE"
    return {
        "version": VERSION,
        "route": route,
        "conflicts": conflicts,
        "high_priority": high,
        "reference": screen["peers"].get("reason"),
        "blockers": list(blockers),
        "tasks": actions,
        "acquisition": annual.get("acquisition", []),
        "open_checks": sorted(q["rule"] for q in checks if q["status"] == "open"),
    }


def allocate(records, budget):
    """Allocate analyst slots across already verified annual assessments.

    Keep the full backlog visible. A repeated export of the same assessment
    consumes one slot, but differing snapshots of a filing are not merged.
    """
    if type(budget) is not int or budget < 0:
        raise ValueError("Expected a nonnegative review budget")
    priority = {"CONFLICT": 0, "RISK": 1, "EVIDENCE": 2, "POLICY": 3}
    queue = {}
    completed = set()
    for record in records:
        a, inputs = record["assessment"], record["inputs"]
        plan = a["review_plan"]
        key = (
            record["certificate"]["input_hash"],
            record["certificate"]["output_hash"],
        )
        if plan["route"] == "COMPLETE":
            if (
                a["final_decision"] != "PASS"
                or plan["open_checks"]
                or plan["conflicts"]
                or plan["high_priority"]
            ):
                raise ValueError("Inconsistent completion")
            completed.add(key)
            continue
        pairs = a["final_sensitivity"]["pairs"]
        queue[key] = {
            "cik": inputs["annual"]["cik"],
            "accession": inputs["annual"]["accession"],
            "input_hash": key[0],
            "output_hash": key[1],
            "decision": a["final_decision"],
            "route": plan["route"],
            "alerts": plan["high_priority"],
            "conflicts": plan["conflicts"],
            "joint_only": pairs["joint_only"],
            "tasks": plan["tasks"],
            "blockers": plan["blockers"],
        }
    ordered = sorted(
        queue.values(),
        key=lambda row: (
            priority[row["route"]],
            -len(row["alerts"]),
            -(row["joint_only"] or 0),
            row["accession"],
            row["input_hash"],
            row["output_hash"],
        ),
    )
    return {
        "assigned": ordered[:budget],
        "waiting": ordered[budget:],
        "complete": len(completed),
    }
