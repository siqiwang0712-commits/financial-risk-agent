"""Present a verified record without rerunning scoring or authorization."""

import csv
import io
import json

from fastapi.responses import Response

from .report import annual_pdf, render_pdf


def management(a):
    f = a["filing"]
    metrics = a["metrics"]
    findings = [r["rationale"] for r in a["triggered_rules"]]
    available = sum(m["value"] is not None for m in metrics.values())
    limits = []
    if f["source"] == "cache":
        limits.append(
            "Historical extract limited to current assets and current liabilities. Confirm both amounts against the filing."
        )
    if (f.get("check") or {}).get("status") == "DATE_MISMATCH":
        limits.append(
            f"Cache date {f['period']} differs from statement date {f['check']['statement']}. Reconcile the original filing."
        )
    if f["source"] == "PDF":
        limits.append(
            "Confirm the issuer, reporting year and unit scale against the uploaded document."
        )
    if f["narrative"] != "excerpts reviewed":
        limits.append(
            "Disclosure review incomplete ("
            + f["narrative"]
            + "). Inspect risk factors and auditor comments."
        )
    if f.get("conflicting_facts"):
        limits.append(
            "Check conflicting SEC values for " + ", ".join(f["conflicting_facts"])
        )
    limits.extend(f.get("warnings", []))
    limits.extend(a["missing_information"])
    return {
        "summary": f"{available} of {len(metrics)} indicators could be calculated. {len(findings)} rules triggered. Scores are uncalibrated risk indices.",
        "findings": findings,
        "review": limits,
        "follow_up": "Refer the evidence gaps to a reviewer before use."
        if limits or a["human_review_required"] or a["final_decision"] == "ABSTAIN"
        else "Check the cited figures before acting.",
    }


def cell(v):
    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + v
    return v


def export_response(record, kind):
    a = record["assessment"]
    f = record.get("filing") or a["filing"]
    m = record["management"]
    b = record["certificate"]
    ext = kind
    if kind == "pdf" and "overview" in record:
        body = annual_pdf(record)
        mime = "application/pdf"
    elif kind == "pdf":
        buf = io.BytesIO()
        lines = [
            "FINRISK   /   MANAGEMENT REPORT",
            f"{a['company']}   FY {a['reporting_period']}   |   {f['source']}",
            f"Final decision: {a['final_decision']}   |   {b['calibration_status']}",
            m["summary"],
            m["follow_up"],
            "FINDINGS",
            *(m["findings"] or ["No rule triggered on the available inputs."]),
            "REVIEW PRIORITIES",
            *m["review"],
            *a["assurance"]["reason_codes"],
            "INDICATORS   /   RAW RATIOS, DAYS AND REPORTED AMOUNTS",
            "Check currency and scale against the PDF."
            if f["source"] == "PDF"
            else "Monetary amounts in USD.",
        ]
        for k, v in a["metrics"].items():
            value = (
                v["value"]
                if v["value"] is not None
                else v["missing_reason"] or "Unavailable"
            )
            lines.append(f"{k.replace('_', ' ')}: {value}    ({v['formula']})")
        lines += [
            "MODELS",
            *[
                f"{v['name']}: {v['applicability']} | {v['interpretation']}"
                for v in a["models"]
            ],
            "SOURCE AND RECORD",
            str(f.get("url") or f.get("sha256")),
            str(f.get("period") or a["reporting_period"]),
            record["id"],
            b["policy_version"],
            b["certificate_hash"],
        ]
        render_pdf(lines, buf, "FinRisk management report")
        body = buf.getvalue()
        mime = "application/pdf"
    elif kind == "csv":
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        checks = {q["metric"]: q for q in record.get("brief", {}).get("checks", [])}
        peers = a.get("annual_screen", {}).get("peers", {}).get("metrics", {})
        screen = a.get("annual_screen", {})
        context = {k + "_status": v for k, v in a.get("context_status", {}).items()}
        if sensitivity := a.get("final_sensitivity"):
            context.update(
                verification_loss_trials=sensitivity["completed"],
                final_decision_changes=sensitivity["changes"],
                unevaluated_trials=sensitivity["not_evaluated"],
            )
            if pairs := sensitivity.get("pairs"):
                context.update(pair_trials=pairs["completed"], pair_changes=pairs["changes"],
                               joint_only=pairs["joint_only"], pairs_not_evaluated=pairs["not_evaluated"])
        if plan := a.get("review_plan"):
            context.update(review_route=plan["route"], next_fields="|".join(x["field"] for x in plan["tasks"]),
                           recovered_fields="|".join(x["field"] for x in plan["acquisition"] if x["status"] == "VERIFIED"))
        if prediction := screen.get("outlook"):
            context["historical_deterioration_percentile"] = prediction["percentile"]
        if reg := screen.get("regulatory"):
            context["parent_rssd"] = reg["rssd"]
            context.update(
                {code + "_pct": m["value"] for code, m in reg["metrics"].items()}
            )
        stats = ("n", "median", "rank") if peers else ()
        fields = (
            (
                "rule",
                "operator",
                "threshold",
                "basis",
                "value",
                "status",
                "if_above",
                "crossing_usd",
            )
            if checks
            else ()
        )
        writer.writerow(
            [
                "record",
                "company",
                "year",
                "source",
                "metric",
                "value",
                "formula",
                "missing",
                "input_units",
                "policy",
                "decision",
                *("check_" + field for field in fields),
                *("peer_" + field for field in stats),
                *context,
            ]
        )
        for k, v in a["metrics"].items():
            if f.get("entity_type") == "bank" and checks and k not in checks:
                continue
            units = ", ".join(
                sorted({r["unit"] for r in v["source_refs"] if r.get("unit")})
            )
            writer.writerow(
                map(
                    cell,
                    [
                        record["id"],
                        a["company"],
                        a["reporting_period"],
                        f.get("url") or f.get("sha256"),
                        k,
                        v["value"],
                        v["formula"],
                        v["missing_reason"],
                        units,
                        b["policy_version"],
                        a["final_decision"],
                        *(checks.get(k, {}).get(field) for field in fields),
                        *(peers.get(k, {}).get(field) for field in stats),
                        *context.values(),
                    ],
                )
            )
        body = output.getvalue().encode()
        mime = "text/csv"
    else:
        body = json.dumps(
            b if kind == "certificate" else record,
            default=str,
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
        mime = "application/json"
        ext = "json"
    return Response(
        body,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{record["id"]}-{"certificate" if kind == "certificate" else "report"}.{ext}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
