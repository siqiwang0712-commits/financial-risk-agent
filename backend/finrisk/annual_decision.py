"""Admit verified negative findings only within a fully resolved annual screen.

Unchanged adverse signals retain their original contributions. A negative
finding carries the configured dimension base, never an invented zero.
"""

import json
import logging

from .banking import SPECS, bank_checks
from .enterprise.fusion import hierarchical_escalation
from .industry import FEATURES, PEER_HASH, peers
from .outlook import MODEL_SHA, outlook
from .regulatory import REG_HASH, regulatory
from .screening import filing_checks
from .severity import severity_label

VERSION = "annual-six/v3:" + PEER_HASH
CONTEXT_VERSIONS = {"outlook": MODEL_SHA, "regulatory": REG_HASH}


def validate_context(name, result):
    """Check the contract consumed by JSON, PDF, CSV and the browser."""
    if result is None:
        return
    json.dumps(result, allow_nan=False)
    if name == "outlook":
        if (
            result["model_sha256"] != MODEL_SHA
            or not 0 <= result["percentile"] <= 100
            or not 0 <= result["observed"] <= result["total"]
            or result["reference_n"] <= 0
            or result["features"].keys() != result["contributions"].keys()
        ):
            raise ValueError("Invalid historical rank")
    elif (
        result["artifact"] != REG_HASH
        or not result["rssd"]
        or not result["period"]
        or not result["source"]
        or list(result["metrics"]) != ["BHCAP793", "BHCA7206", "BHCA7205", "BHCA7204"]
        or any(
            m["n"] <= 0
            or not 0 <= m["rank"] <= 1
            or any(type(m[k]) not in (float, int) for k in ("value", "median"))
            or (m["prior"] is not None and type(m["prior"]) not in (float, int))
            for m in result["metrics"].values()
        )
    ):
        raise ValueError("Invalid capital metrics")


def attach_context(payload, inputs, unavailable=()):
    """Only after authorization. Never use an unverified fallback artifact."""
    screen = payload["annual_screen"]
    status = {}
    bank = inputs["entity_type"] == "bank"
    for name, loader, applicable in (
        ("outlook", outlook, not bank),
        ("regulatory", regulatory, bank),
    ):
        if not applicable:
            status[name] = "NOT_APPLICABLE"
        elif name in unavailable:
            status[name] = "UNAVAILABLE"
        else:
            try:
                result = loader(inputs, inputs["annual"])
                validate_context(name, result)
            except Exception:  # noqa: BLE001 - isolate only these optional readers
                logging.getLogger(__name__).warning(
                    "Optional annual context unavailable: %s", name
                )
                status[name] = "UNAVAILABLE"
            else:
                screen[name] = result
                status[name] = "AVAILABLE" if result is not None else "NO_MATCH"
    payload["context_status"] = status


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
    if filing.get("balance_proof"):
        keys += ("balance_proof",)
    if filing.get("liquidity_proof"):
        keys += ("liquidity_proof",)
    if filing.get("acquisition"):
        keys += ("acquisition",)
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
        "outlook": None,
        "regulatory": None,
    }
    # When inventory is unavailable the lower endpoint is a witness for
    # the policy test only. Every feasible value must also clear peer bounds.
    for q in rows:
        if "cash" in q.get("bound_inputs", []):
            upper = next(r["value"] for r in rows if r["metric"] == "current_ratio")
            bounds = reference.feature_bounds.get("quick_ratio") if reference else None
            if (
                not bounds
                or upper is None
                or not bounds[0] <= q["value"] <= upper <= bounds[1]
            ):
                return None, []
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
            payload["reporting_observability"][metric] = "cash" not in q.get(
                "bound_inputs", []
            )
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
                "rule_version": ctx["liquidity_proof"]
                if "cash" in q.get("bound_inputs", [])
                else ctx["balance_proof"]
                if "total_liabilities" in q.get("bound_inputs", [])
                else VERSION,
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
