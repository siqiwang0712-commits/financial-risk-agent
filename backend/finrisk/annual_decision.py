"""Admit verified negative findings only within a fully resolved annual screen.

Unchanged adverse signals retain their original contributions. A negative
finding carries the configured dimension base, never an invented zero.
"""

import hashlib

from .banking import SPECS, bank_checks
from .enterprise.fusion import hierarchical_escalation
from .industry import FEATURES, PEER_HASH, peers
from .outlook import MODEL_SHA, outlook
from .regulatory import REG_HASH, regulatory
from .screening import filing_checks
from .severity import severity_label

VERSION = (
    "annual-six/v2:"
    + hashlib.sha256((PEER_HASH + REG_HASH + MODEL_SHA).encode()).hexdigest()
)


def filing_context(filing):
    keys = (
        "cik",
        "sic",
        "period",
        "filed",
        "accession",
        "conflicting_facts",
        "html_sha256",
    )
    return {key: filing[key] for key in keys}


def prepare_screen(payload, inputs, pipeline):
    ctx = inputs["annual"]
    if inputs["entity_type"] == "bank":
        rows = bank_checks(payload["metrics"])
        reference, report = None, {"reason": "BANK", "metrics": {}}
        domains = {row["rule"]: spec[-2] for row, spec in zip(rows, SPECS, strict=True)}
    else:
        rows = filing_checks(inputs, ctx)
        reference, report = peers(ctx, rows, inputs["entity_type"])
        domains = {r["id"]: r["category"] for r in pipeline.rules.rules}
    payload["annual_screen"] = {
        "checks": rows,
        "peers": report,
        "admitted": False,
        "outlook": outlook(inputs, ctx),
        "regulatory": regulatory(inputs, ctx),
    }
    signals = payload["triggered_rules"]
    triggered = {s["rule_id"] for s in signals}
    dims = payload["dimensions"]
    original = hierarchical_escalation(
        {k: v["score"] for k, v in dims.items()},
        payload["evidence_coverage"],
        payload["confidence"],
        pipeline.decision_policy,
    )
    # Extend a fully supported low-risk proposal or an empty score only.
    # Escalations, suppressed families, model and disclosure flags stay intact.
    eligible = not signals or (
        original.decision.value == "PASS"
        and triggered == {rid for d in dims.values() for rid in d["key_drivers"]}
        and all(
            s["rule_id"] in domains
            and s["severity"] in ("low", "medium")
            and s["source_refs"]
            and all(
                e["verified"] and e["source"] == "SEC Inline XBRL"
                for e in s["source_refs"]
            )
            for s in signals
        )
    )
    if (
        not eligible
        or payload.get("human_review_required")
        or not ctx["html_sha256"]
        or ctx["conflicting_facts"]
        or payload.get("contradictions")
        or (triggered and payload["evidence_coverage"] != 1)
        or any(
            (q["basis"] != "exact" and not q.get("bound_inputs"))
            or (q["rule"] in triggered) != (q["status"] == "alert")
            or (
                not q.get("bound_inputs")
                and payload["metrics"][q["metric"]]["value"] != q["value"]
            )
            for q in rows
        )
    ):
        return None, []
    # Every adverse path must be valid on its own. Never use extra paths
    # to promote a partially verified proposal.
    paths = []
    base = pipeline.scoring["base_score"]
    for q in rows:
        metric = q["metric"]
        if metric in FEATURES:
            payload["financial_features"][metric] = q["value"]
            payload["reporting_observability"][metric] = True
        if q["status"] == "alert":
            continue
        keys = q.get("bound_inputs") or list(payload["metrics"][metric]["inputs"])
        provenance = {
            k: [
                e
                for e in inputs["source_map"][k.removeprefix("prior_")]
                if (
                    e["fiscal_year"] == inputs["year"] - 1
                    if k.startswith("prior_")
                    else e["period"] == ctx["period"]
                )
            ]
            for k in keys
        }
        domain = domains[q["rule"]]
        dim = payload["dimensions"][domain]
        if dim["score"] is None:
            dim.update(score=base, level=severity_label(base), coverage=1.0)
        paths.append(
            {
                "reason_code": "CLEAR_" + q["rule"],
                "risk_domain": domain,
                "rule_or_model": "annual_condition",
                "rule_version": VERSION,
                "required_inputs": keys,
                "input_provenance": provenance,
                "source_evidence": [e for refs in provenance.values() for e in refs],
                "material_claim": f"{q['rule']} did not trigger on {ctx['period']}",
                "condition": q,
                "evidence_path_status": "VERIFIED",
                "fusion_contribution": {
                    "method": "hierarchical_escalation",
                    "dimension_score": base,
                    "role": "supporting",
                },
                "path": [
                    "document",
                    "financial_value",
                    "metric",
                    "verified_non_trigger",
                    "fusion",
                    "decision",
                ],
            }
        )
    payload["annual_screen"]["admitted"] = True
    payload["evidence_coverage"] = 1.0
    return reference, paths


def extend_trace(trace, paths, payload, scoring):
    if not paths:
        return
    # The original trace stores the entire dimension score on every path.
    # Rebuild the sum of retained deltas when a shared source is removed.
    deltas = {s["rule_id"]: s["score_delta"] for s in payload["triggered_rules"]}
    for path in trace["paths"]:
        path["fusion_contribution"].update(
            base=scoring["base_score"], delta=deltas[path["reason_code"]]
        )
    trace["paths"].extend(paths)
    trace["material_path_count"] += len(paths)
    trace["verified_path_count"] += len(paths)
    trace["proof_coverage"] = round(
        trace["verified_path_count"] / trace["material_path_count"], 3
    )
