"""Counterfactual verification loss after authorization, with bounded pair search."""

from dataclasses import asdict, replace
from itertools import combinations
from math import comb

from .assurance.evidence import evidence_identifier

VERSION = "annual-verification-loss/v1"
PAIR_VERSION = "annual-pairs/v1"
MAX_TRIALS = 24
MAX_PAIRS = 78


def _trial(ids, sources, source_map, rerun):
    refs = [item for node in ids for item in sources[node]]
    changed = {
        ref: replace(
            ref,
            source="SEC Company Facts",
            verified=False,
            verification_status="located",
        )
        for _, ref in refs
    }
    result = rerun(
        {
            key: [changed.get(ref, ref) for ref in group]
            for key, group in source_map.items()
        }
    )
    return refs, result


def _result(trial, baseline):
    if trial.status == "FAILED" or not trial.assurance:
        return {"final_decision_impact": None}
    return {
        "score": trial.risk_score,
        "admitted": trial.assessment["annual_screen"]["admitted"],
        "proposed_decision": trial.proposed_decision,
        "final_decision": trial.decision,
        "final_decision_impact": trial.decision != baseline,
        "blockers": list(trial.assurance["diagnostics"]["authorization_blockers"]),
    }


def _summary(rows, eligible):
    completed = [r for r in rows if r["final_decision_impact"] is not None]
    return {
        "eligible": eligible,
        "completed": len(completed),
        "not_evaluated": eligible - len(completed),
        "changes": sum(r["final_decision_impact"] for r in completed)
        if completed
        else None,
        "trials": rows,
    }


def evaluate(state, source_map, rerun, *, pairs=True):
    """Retain amounts and downgrade all aliases of each selected source together."""
    nodes = state.assurance["evidence_assurance"]["verified_evidence_ids"]
    sources = {}
    for key, group in source_map.items():
        for ref in group:
            if ref.verified and ref.source == "SEC Inline XBRL":
                identity = evidence_identifier(asdict(ref))
                sources.setdefault(identity, []).append((key, ref))
    eligible = [node for node in nodes if node in sources]
    trials = []
    for node in eligible[:MAX_TRIALS]:
        refs, trial = _trial([node], sources, source_map, rerun)
        trials.append(
            {
                "evidence_id": node,
                "inputs": sorted({key for key, _ in refs}),
                "periods": sorted({ref.period for _, ref in refs if ref.period}),
                **_result(trial, state.decision),
            }
        )
    report = {
        "version": VERSION,
        "baseline": state.decision,
        **_summary(trials, len(eligible)),
    }
    if not pairs:
        return report

    # Prefer pairs that may uncover dependence invisible to both single tests.
    # A failed single cannot support this comparison. Count its pairs as untested.
    singles = {
        r["evidence_id"]: r for r in trials if r["final_decision_impact"] is not None
    }

    def order(ids):
        left, right = (singles[k] for k in ids)
        return (
            left["final_decision_impact"] + right["final_decision_impact"],
            -len(set(left["inputs"]) | set(right["inputs"])),
            ids,
        )

    queue = sorted(combinations(sorted(singles), 2), key=order)
    joint = []
    for ids in queue[:MAX_PAIRS]:
        _, trial = _trial(ids, sources, source_map, rerun)
        row = _result(trial, state.decision)
        impact = row["final_decision_impact"]
        joint.append(
            {
                "evidence_ids": list(ids),
                "joint_only": None
                if impact is None
                else impact
                and not any(singles[k]["final_decision_impact"] for k in ids),
                **row,
            }
        )
    summary = _summary(joint, comb(len(eligible), 2))
    report["pairs"] = {
        "version": PAIR_VERSION,
        "joint_only": sum(r["joint_only"] is True for r in joint)
        if summary["completed"]
        else None,
        **summary,
    }
    return report
