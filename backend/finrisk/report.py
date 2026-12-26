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
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.platypus import (
        CondPageBreak,
        Paragraph,
        SimpleDocTemplate,
        Table,
        TableStyle,
    )

    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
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
        cjk = any(ord(ch) > 0x3000 for ch in str(s))
        return Paragraph(
            escape(str(s)),
            ParagraphStyle(
                "report",
                fontName="STSong-Light"
                if cjk
                else "Times-Bold"
                if size > 12
                else "Helvetica",
                wordWrap="CJK" if cjk else None,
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

    put(a["company"], 23)
    put(
        f"{f['form']}   /   Period ended {f['period']}   /   Decision   {a['final_decision']}"
    )
    brief = record["brief"]
    rules = {r["rule_id"]: r for r in a["triggered_rules"]}
    summary = record["management"]
    put("Review priorities   /   优先核对", 15)
    decision = {
        "REVIEW": "需人工复核",
        "ABSTAIN": "证据不足，暂不判断",
        "PASS": "年报规则筛查通过",
    }.get(a["final_decision"], a["final_decision"])
    put(
        decision
        + " · "
        + ("未使用模型解读披露" if f["model"] == "disabled" else f["narrative"])
    )
    bank = f.get("entity_type") == "bank"
    put("仅供年报筛查，未授权自动授信。 Annual screening only. No automatic credit approval.",9)
    for item in brief["priorities"]:
        rule = rules[item["id"]]
        put(item["id"] + "   " + item["zh"] + "。 " + item["next"][0], 11)
        put(rule["rationale"] + " " + item["next"][1], 9)
        put("  /  ".join(rule["evidence"]), 9)
    for zh, en in brief["changes"] + brief["notes"]:
        put(zh + "   /   " + en, 9)
    put(
        f"{summary['coverage']} of {summary['total']} core indicators available. See the appendix for missing inputs.",
        8,
    )
    story.append(CondPageBreak(200))
    put("Bank diagnostics   /   银行业专项核验" if bank else "Six financial checks   /   六项财务核验", 15)
    checks = []
    for check in brief.get("checks", []):
        value = check["value"]
        prefix = {"upper": "<= ", "lower": ">= "}.get(check["basis"], "")
        shown = "—"
        if value is not None:
            shown = str(value) if prefix else format(value, ".8g")
            if float(shown) == check["threshold"] != value:
                shown = str(value)
        checks.append(
            [
                check["rule"],
                check["metric"].replace("_", " ").capitalize(),
                prefix + shown,
                f"{check['operator']} {check['threshold']:g}",
                {"alert": "Triggered", "clear": "Not triggered", "open": "Unresolved"}[
                    check["status"]
                ],
            ]
        )
    table(
        [["Rule", "Measure", "Value or bound", "Trigger", "Result"]] + checks,
        [60, 139, 117, 75, 111],
    )
    put(
        "Ratios use raw units. Free cash flow is in USD. Bounds establish only the direction of a screen. These checks do not authorize a company decision.",
        8,
    )
    for q in brief.get("checks", []):
        if "if_above" in q:
            field = q["if_above"].replace("_", " ")
            put(
                f"{q['rule']} remains open. It triggers if {field} (magnitude) exceeds USD {q['crossing_usd']:,}.",
                9,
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
        "Amounts in USD millions. Margin changes in percentage points. Days use average balances when available, otherwise ending balances. A dash indicates missing or non-comparable data.",
        8,
    )
    story.append(CondPageBreak(150))
    put("Other findings", 15)
    for item in brief["others"]:
        rule = rules[item["id"]]
        put(f"{rule['severity'].upper()}   /   {rule['rule_id']}   {rule['rationale']}")
        put(" · ".join(map(str, rule["evidence"])), 9)
    if not brief["others"]:
        put("No additional findings.")
    for item in brief["priorities"] + brief["others"]:
        if item["related"]:
            put(item["id"] + " also groups " + ", ".join(item["related"]), 9)
    screen = a.get("annual_screen", {})
    if sensitivity := a.get("final_sensitivity"):
        story.append(CondPageBreak(90))
        put("Evidence sensitivity   /   最终结论敏感性", 15)
        if sensitivity["completed"]:
            put(f"Final decision changed in {sensitivity['changes']} of {sensitivity['completed']} completed trials. Each trial downgrades one verified financial source, keeps the amount and repeats authorization.", 9)
        else:
            put("No completed verification-loss trials.", 9)
        if sensitivity["not_evaluated"]:
            put(f"Unevaluated sources: {sensitivity['not_evaluated']}", 9)
        put("每次降低一项财务证据的核验等级并重新筛查。结果仅用于敏感性分析，不代表误判率。", 9)
    for name, status in a.get("context_status", {}).items():
        if status == "UNAVAILABLE":
            title = "Historical ranking" if name == "outlook" else "FR Y-9C capital"
            put(title + " unavailable. The financial screen was calculated independently.", 9)
    if prediction := screen.get("outlook"):
        story.append(CondPageBreak(92))
        put("12-month deterioration rank   /   未来十二个月财务恶化排序", 15)
        put(f"P{prediction['percentile']:.1f}   ·   {prediction['reference_n']} historical observations   ·   {prediction['observed']}/{prediction['total']} features observed")
        put("历史分位仅供排序，不代表违约概率，不影响筛查结论。 Higher ranks indicate greater relative concern. No probability or decision authority.", 9)
    if reg := screen.get("regulatory"):
        story.append(CondPageBreak(164))
        put("FR Y-9C   /   银行控股公司监管资本", 15)
        put(f"FFIEC · RSSD {reg['rssd']} · {reg['period']} · {next(iter(reg['metrics'].values()))['n']} other parents. Descriptive snapshot only.",9)
        table([["Metric", "Code", "Reported", "Prior", "Peer median"]] +
            [[label,code,f"{v['value']:.2f}%", "—" if v["prior"] is None else f"{v['prior']:.2f}%",f"{v['median']:.2f}%"]
            for label,(code,v) in zip(("CET1","Tier 1","Total capital","Leverage"),reg["metrics"].items(),strict=True)], [108,110,100,84,100])
    reference = screen.get("peers", {})
    if reference.get("metrics"):
        put("Industry reference   /   行业参考", 15)
        put(f"{reference['sector']} · SEC filings through {reference['as_of']}. Issuer excluded. Percentiles describe values, not risk.", 9)
        table([["Measure", "Issuers", "Median", "Percentile"]] +
            [[k, str(v["n"]), format(v["median"], ".5g"), "—" if v["rank"] is None else f"{100*v['rank']:.1f}"]
            for k,v in reference["metrics"].items()], [185,90,110,117])
    if not bank:
        put("Financial screens", 15)
    for v in ([] if bank else a["models"]):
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
    put("Decision and evidence", 15)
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
            for k, v in a["metrics"].items() if not bank or k.startswith("bank_")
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
