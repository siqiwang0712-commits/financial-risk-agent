"""Single-source verification loss, evaluated after (never inside) authorization."""

from dataclasses import asdict, replace

from .assurance.evidence import evidence_identifier

VERSION = "annual-verification-loss/v1"
MAX_TRIALS = 24


def evaluate(state, source_map, rerun):
    """Change every alias of an identified fact together. Retain reported amounts."""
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
        refs = sources[node]
        changed = {
            ref: replace(
                ref,
                source="SEC Company Facts",
                verified=False,
                verification_status="located",
            )
            for _, ref in refs
        }
        trial = rerun(
            {
                key: [changed.get(ref, ref) for ref in group]
                for key, group in source_map.items()
            }
        )
        row = {
            "evidence_id": node,
            "inputs": sorted({key for key, _ in refs}),
            "periods": sorted({ref.period for _, ref in refs if ref.period}),
            "final_decision_impact": None,
        }
        if trial.status != "FAILED" and trial.assurance:
            row.update(
                score=trial.risk_score,
                admitted=trial.assessment["annual_screen"]["admitted"],
                proposed_decision=trial.proposed_decision,
                final_decision=trial.decision,
                final_decision_impact=trial.decision != state.decision,
                blockers=list(trial.assurance["diagnostics"]["authorization_blockers"]),
            )
        trials.append(row)
    completed = [r for r in trials if r["final_decision_impact"] is not None]
    return {
        "version": VERSION,
        "baseline": state.decision,
        "eligible": len(eligible),
        "completed": len(completed),
        "not_evaluated": len(eligible) - len(completed),
        "changes": sum(r["final_decision_impact"] for r in completed)
        if completed
        else None,
        "trials": trials,
    }
