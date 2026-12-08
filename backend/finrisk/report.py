from __future__ import annotations

from pathlib import Path
from textwrap import wrap

from .domain import Assessment


def render_text_report(a: Assessment, decision: dict | None = None) -> str:
    """Render the assessment as text.

    `Assessment.overall_score` is the *weighted* dimension aggregate, which is not
    the score the decision was derived from: `pipeline.decide` publishes the fusion
    score as `overall_score` and keeps the weighted aggregate under
    `legacy_weighted_score`. Printing the weighted aggregate under an "Overall
    Risk" heading made this report state 39.1/100 (Low) for the same input the
    engine decided ABSTAIN on with a fusion score of 73.0 (High). Each number now
    carries its own label, and the decision-bearing score is printed only when the
    decision payload is supplied.
    """
    lines = [
        f"FINRISK ASSESSMENT — {a.company}",
        f"Reporting period: {a.reporting_period}",
    ]
    score = decision.get("overall_score") if decision else None
    if decision and score is not None:
        lines.append(f"Decision: {decision.get('final_decision', 'ABSTAIN')}")
        lines.append(
            f"Decision-bearing risk score: {score}/100 ({decision.get('risk_level', 'Unknown')})"
        )
    lines += [
        f"Weighted dimension score: {a.overall_score}/100 ({a.risk_level})",
        f"Evidence quality index: {a.confidence:.2f} (UNCALIBRATED; not a probability)",
        a.disclaimer,
        "",
        "EIGHT RISK DIMENSIONS",
    ]
    lines.append(
        "Evidence-quality components: "
        + ", ".join(f"{k}={v:.2f}" for k, v in a.confidence_components.items())
    )
    for name, d in a.dimensions.items():
        display = "N/A" if d["score"] is None else f"{d['score']}/100"
        lines.append(
            f"- {name}: {display} ({d['level']}); drivers: {', '.join(d['key_drivers']) or 'none triggered'}"
        )
    lines += ["", "QUANTITATIVE MODELS"] + [
        f"- {m.name}: {m.output if m.output is not None else 'N/A'} — {m.interpretation}; missing: {', '.join(m.missing_components) or 'none'}"
        for m in a.models
    ]
    lines += ["", "TRIGGERED RULES"]
    for r in a.triggered_rules:
        lines.append(
            f"- {r.rule_id} [{r.severity}] {r.rationale} Evidence: {', '.join(r.evidence)}"
        )
        lines.extend(
            f"  Source: {e.document}, page {e.page}: {e.source_text} [{e.verification_status}]"
            for e in r.source_refs
        )
    lines += ["", "CONTRADICTIONS"] + [
        f"- {c.management_claim} | {'; '.join(c.conflicting_evidence)} | {c.interpretation}"
        for c in a.contradictions
    ]
    lines += ["", "MISSING INFORMATION"] + (
        a.missing_information or ["- None identified."]
    )
    return "\n".join(lines)


def export_pdf(a: Assessment, path: str | Path, decision: dict | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    render_pdf(
        render_text_report(a, decision).splitlines(),
        str(path),
        f"FinRisk Assessment - {a.company}",
    )
    return path


def render_pdf(lines, target, title):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise RuntimeError("PDF export requires reportlab.") from exc
    c = canvas.Canvas(target, pagesize=A4)
    w, h = A4
    y = h - 50
    page = 1
    c.setTitle(title)
    c.setAuthor("FinRisk-Agent")

    def footer():
        c.setFont("Helvetica", 7)
        c.setFillColorRGB(0.35, 0.35, 0.35)
        c.drawRightString(w - 40, 25, f"FinRisk-Agent | Page {page}")
        c.setFillColorRGB(0, 0, 0)

    for raw in lines:
        safe = raw.replace("—", "-").replace("–", "-")
        chunks = wrap(
            safe, width=92, break_long_words=True, break_on_hyphens=False
        ) or [""]
        for line in chunks:
            if y < 48:
                footer()
                c.showPage()
                page += 1
                y = h - 50
            c.setFont("Helvetica-Bold" if line.isupper() else "Helvetica", 9)
            c.drawString(40, y, line)
            y -= 12
    footer()
    c.save()


def annual_pdf(record):
    """Render the same verified record used by the browser, including source locators."""
    from io import BytesIO
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (
        CondPageBreak,
        Paragraph,
        SimpleDocTemplate,
        Table,
        TableStyle,
    )

    buf = BytesIO()
    a, f, c = record["assessment"], record["filing"], record["certificate"]
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=58,
        bottomMargin=50,
        title=a["company"] + " | Annual financial review",
        author="FinRisk",
    )
    green = colors.HexColor("#123e32")
    story = []

    def para(s, size=10, *, keep=True):
        return Paragraph(
            escape(str(s)),
            ParagraphStyle(
                "report",
                fontName="Times-Bold" if size > 12 else "Helvetica",
                fontSize=size,
                leading=size * 1.3,
                textColor=green,
                spaceBefore=8 if size > 12 else 0,
                spaceAfter=5,
                keepWithNext=size > 12 and keep,
            ),
        )

    def put(s, size=10):
        story.append(para(s, size))

    def table(rows, width):
        style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), green),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.HexColor("#edf3ef"), colors.white],
                ),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
        story.append(
            Table(
                [rows[0]] + [[para(x, 8) for x in row] for row in rows[1:]],
                colWidths=width,
                repeatRows=1,
                style=style,
            )
        )

    def frame(canvas, doc):
        canvas.setFillColor(green)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(46, 810, "FINRISK     /     ANNUAL FINANCIAL REVIEW")
        canvas.drawRightString(549, 810, f["period"])
        canvas.setFont("Helvetica", 8)
        canvas.drawString(46, 28, f["accession"] + "   /   " + c["created_at"][:10])
        canvas.drawRightString(549, 28, str(doc.page))

    risk = record.get("risk_assessment")
    put(a["company"], 23)
    if risk:
        put(
            f"{f['form']}  /  {f['period']}  /  {risk['rating']}  /  {risk['score'] if risk['score'] is not None else 'Unrated'}  /  {record['assessment_status']}"
        )
        put(
            f"Outlook {risk['outlook']}  /  Sensitivity {risk['sensitivity_range'][0]} to {risk['sensitivity_range'][1]}. {risk['scope']}",
            9,
        )
    else:
        put(a["final_decision"])
    put("Executive summary", 15)
    summary = record["management"]
    if risk:
        put(record["executive_summary"])
    if record.get("assessment_confidence"):
        conf = record["assessment_confidence"]
        put(f"As of {conf['as_of']} · {conf['stability'].title()} rating", 10)
        if conf["critical_gaps"]:
            put(
                "Unresolved critical checks: "
                + ", ".join(v.replace("_", " ") for v in conf["critical_gaps"]),
                9,
            )
    if not record.get("industry_analysis", {}).get("financial"):
        put(" ".join(summary["findings"]))
    put(
        f"{summary['coverage']} of {summary['total']} core indicators available. See the appendix for missing inputs.",
        8,
    )
    story.append(CondPageBreak(110))
    put("Financial overview", 15)
    table(
        [
            [
                "Indicator",
                f["period"],
                (f["previous"] or {}).get("period", "Previous"),
                "Change",
            ]
        ]
        + record["overview"],
        [145, 119, 119, 119],
    )
    put(
        "Amounts in USD millions. Margin changes in percentage points. Days use average balances. A dash indicates missing or non-comparable data.",
        8,
    )
    story.append(CondPageBreak(150))
    if risk:
        put("Risk dimensions", 18)
        table(
            [["Dimension", "Rating", "Score", "Checks", "Trend"]]
            + [
                [
                    d["name"].replace("_", " ").title(),
                    d["rating"],
                    d["score"] if d["score"] is not None else "—",
                    f"{d['executed']} / {d['applicable']}",
                    d["trend"],
                ]
                for d in record["risk_dimensions"]
            ],
            [135, 100, 60, 65, 142],
        )
        p = record["industry_analysis"]
        put(f"{p['name']} · Review {p['focus']}. {p['benchmark']}", 9)
        if p.get("sector_metrics"):
            table(
                [["Sector indicator", "Reported change or ratio"]]
                + [
                    [
                        k.replace("_", " ").title(),
                        f"{v:.2%}" if v is not None else "Unavailable",
                    ]
                    for k, v in p["sector_metrics"].items()
                ],
                [300, 202],
            )
        for item in f.get("updates", []):
            put(f"{item['form']} filed {item['filed']} · " + item["url"], 8)
        if f.get("exhibit_sha256"):
            put("Financial statements · " + f["statement_url"], 8)
        put("Risk drivers and mitigating factors", 15)
        for line in record["key_risk_drivers"] + record["mitigating_factors"]:
            put(line, 9)
        put("Review priorities", 15)
        for line in record["recommended_actions"]:
            put(line, 9)
        put("Historical performance · USD millions", 15)
        table(
            [["Period", "Revenue", "Net income", "Operating cash", "Assets"]]
            + [
                [row["period"]]
                + [
                    "—"
                    if row["figures"].get(k) is None
                    else f"{row['figures'][k] / 1e6:,.1f}"
                    for k in (
                        "revenue",
                        "net_income",
                        "operating_cash_flow",
                        "total_assets",
                    )
                ]
                for row in record["historical_performance"]
            ],
            [87, 100, 95, 115, 105],
        )
        put("Illustrative shocks · no forecast", 15)
        if record["scenario_analysis"]:
            table(
                [["Scenario", "Assumption and formula", "Result · USD m"]]
                + [
                    [
                        v["name"],
                        v["formula"] + ". " + v.get("interpretation", ""),
                        f"{v['usd'] / 1e6:,.2f}",
                    ]
                    for v in record["scenario_analysis"]
                ],
                [125, 267, 110],
            )
        else:
            put("Sector-specific stress inputs unavailable.")
    else:
        for rule in a["triggered_rules"]:
            put(rule["rationale"])
    put("Financial screens", 15)
    for v in a["models"]:
        put(
            f"{v['name']}   {v['output'] if v['output'] is not None else '—'}   {v['interpretation']} · {v['applicability']}",
            9,
        )
    story.append(CondPageBreak(110))
    put("Disclosure review", 15)
    review = (
        "Saved filing excerpts. No model review was run."
        if f["model"] == "disabled"
        else f"{f['model']} / {f['narrative']}"
    )
    put(review + " · HTML text blocks, 6,000 characters each.")
    for d in record["disclosures"]:
        put(d["claim"])
        put(f"Block {d['evidence']['page']} · {d['evidence']['source_text']}", 9)
    for q in record["excerpts"]:
        put(f"Filing · {q['topic']} · block {q['page']}   {q['text']}", 9)
    story.append(CondPageBreak(120))
    put("Evidence and workflow authorization", 15)
    if risk:
        put(
            record["assurance"]["authorization"]
            + " · Missing checks: "
            + ", ".join(record["evidence"]["unresolved_items"]),
            8,
        )
    put(
        f"Proposal {a['proposed_decision']}   /   Final {a['final_decision']}   /   {c['calibration_status']}"
    )
    put(" · ".join(a["assurance"]["reason_codes"]), 8)
    put(f["url"], 8)
    put(c["policy_version"] + "   /   " + c["certificate_hash"], 8)
    story.append(CondPageBreak(150))
    # The space check protects the heading while allowing the long table to split.
    story.append(para("Appendix   /   Calculations", 18, keep=False))
    table(
        [["Indicator", "Value", "Formula or limitation"]]
        + [
            [
                k,
                format(v["value"], ".7g") if v["value"] is not None else "—",
                v["formula"] if v["value"] is not None else v["missing_reason"],
            ]
            for k, v in a["metrics"].items()
        ],
        [140, 92, 270],
    )
    put("Source amounts   /   USD except share count", 15)
    for link in (f, f.get("previous")):
        if link and link.get("url"):
            put(link["url"], 8)
    for s in f["derivations"] + f["conflicting_facts"]:
        put(s, 8)
    table(
        [["XBRL concept", "Period end", "Context", "Amount"]]
        + [
            [v["concept"], v["end"], v["context"] or "Unmatched", f"{v['amount']:,.0f}"]
            for v in f["facts"]
        ],
        [242, 75, 78, 107],
    )
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return buf.getvalue()
