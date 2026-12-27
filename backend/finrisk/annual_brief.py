"""One display order and explanation for the public page and its PDF.

This projection never changes the frozen inputs, rules, score or certificate.
"""

from .facts import MODEL_METRIC_NAMES
from .metrics import calculate_metrics
from .screening import annual_checks

TITLES = {
    "BANK_001": "贷款净额高于存款余额",
    "BANK_002": "存款余额同比下降",
    "BANK_003": "净利息收入同比下降",
    "BANK_004": "平均资产回报率为负",
    "BANK_005": "账面权益占资产比下降",
    "BANK_006": "贷款损失准备占贷款比重下降",
    "LIQ_001": "流动资产不足以覆盖流动负债",
    "LIQ_002": "短期资金缓冲有限",
    "LIQ_003": "扣除存货后，短期偿付能力偏弱",
    "LIQ_004": "现金对短期负债的覆盖偏低",
    "LIQ_005": "营运资金为负",
    "LIQ_006": "现金余额明显减少",
    "LIQ_007": "短期借款增长，流动性承压",
    "LIQ_008": "现金余额和经营现金流同时走弱",
    "SOL_001": "有息债务相对股东权益偏高",
    "SOL_002": "有息债务超过总资产的一半",
    "SOL_003": "总负债占资产比例偏高",
    "SOL_004": "营业利润对利息支出的覆盖偏弱",
    "SOL_005": "利息保障倍数偏低",
    "SOL_006": "债务相对 EBITDA 偏高",
    "SOL_007": "有息债务增长较快",
    "SOL_008": "账面股东权益为负",
    "SOL_009": "存在债务且 EBITDA 非正",
    "PRO_001": "本期净亏损",
    "PRO_002": "营业利润率偏低",
    "PRO_003": "毛利率明显收缩",
    "PRO_004": "营业利润率明显下降",
    "PRO_005": "营收明显下滑",
    "PRO_006": "净利润明显下滑",
    "PRO_007": "总资产收益率为负",
    "PRO_008": "营收下降并出现营业亏损",
    "CFL_001": "经营活动产生现金净流出",
    "CFL_002": "自由现金流为负",
    "CFL_003": "自由现金流缺口相对营收较大",
    "CFL_004": "经营现金流明显下降",
    "CFL_005": "净利润为正，自由现金流为负",
    "CFL_006": "经营现金净流出，短期借款增加",
    "CFL_007": "经营现金流对净利润的覆盖偏低",
    "EQ_001": "营收与盈利上升，经营现金流下降",
    "EQ_002": "应收账款增速明显高于营收",
    "EQ_003": "存货增速高于营收",
    "EQ_004": "利润缺乏经营现金流支持",
    "EQ_005": "回款周期延长",
    "EQ_006": "存货周转放缓",
    "EQ_007": "净利润为正，经营活动却净流出现金",
    "EQ_008": "现金周转周期延长",
    "ACC_005": "披露显示内部控制存在重大缺陷",
    "BUS_001": "披露显示持续经营能力存在重大疑虑",
    "BUS_003": "企业经营依赖再融资",
    "MODEL_ALTMAN_DISTRESS": "Altman Z 指标低于筛查线",
    "MODEL_BENEISH_ELEVATED": "Beneish M 指标高于筛查线",
    "MODEL_PIOTROSKI_WEAK": "Piotroski F 指标偏低",
    "MODEL_OHLSON_ELEVATED": "Ohlson 指标高于筛查线",
}
CHECKS = {
    "BANK": (
        "结合贷款质量、资金来源与监管报表核对变动。",
        "Check credit quality, funding and regulatory disclosures.",
    ),
    "LIQ": (
        "核对近期付款日和应收账款回款日。",
        "Compare upcoming payment dates with expected collections.",
    ),
    "LIQ_003": (
        "核对存货变现时间与供应商账期。",
        "Compare inventory turnover with supplier payment terms.",
    ),
    "SOL": (
        "查看债务到期表，核对未来一年的还款来源。",
        "Check maturities and funding for the next twelve months.",
    ),
    "SOL_008": (
        "核对累计亏损、回购及其他权益变动。",
        "Check accumulated losses, buybacks and other equity movements.",
    ),
    "PRO": (
        "分开检查收入、成本和一次性损益。",
        "Separate changes in sales, costs and one-off items.",
    ),
    "CFL": (
        "检查营运资金变动和资本支出。",
        "Check working capital movements and capital spending.",
    ),
    "EQ": (
        "核对应收账款、存货和经营现金流的变化。",
        "Reconcile receivables, inventory and operating cash flow.",
    ),
    "MODEL": ("先核对模型适用范围和输入。", "Check the model's scope and its inputs."),
    "ACC": (
        "查阅内部控制报告及整改进展。",
        "Check the controls report and remediation progress.",
    ),
    "BUS": (
        "查阅审计意见和管理层的融资计划。",
        "Check the audit opinion and management's funding plans.",
    ),
}


def ordered_questions(rules):
    # Same representative as scoring.effective_signals. Stable ties preserve rule order.
    groups = {}
    for rule in sorted(rules, key=lambda r: -r["score_delta"]):
        group = (rule["category"], rule.get("family") or rule["rule_id"])
        groups.setdefault(group, []).append(rule)
    priorities, others, categories = [], [], set()
    for group in groups.values():
        rule = group[0]
        rid = rule["rule_id"]
        category = rule["category"]
        target = others
        if len(priorities) < 2 and category not in categories:
            categories.add(category)
            target = priorities
        target.append(
            {
                "id": rid,
                "zh": TITLES.get(rid, rule["rationale"]),
                "next": CHECKS.get(rid)
                or CHECKS.get(
                    rid.split("_")[0], ("核对年报原文。", "Check the original filing.")
                ),
                "related": [r["rule_id"] for r in group[1:]],
                "keys": [s.split("=", 1)[0] for s in rule["evidence"]],
            }
        )
    return priorities, others


def review_notes(record):
    a, f = record["assessment"], record["filing"]
    metrics = a["metrics"]
    notes = []
    if not a["triggered_rules"]:
        notes.append(
            (
                "已核实的数据未触发评分规则，未覆盖的项目仍需单独判断。",
                "No scoring rule fired on available inputs. See coverage below.",
            )
        )
    if not f.get("previous"):
        notes.append(
            (
                "没有可比的上期年报，无法判断同比趋势。",
                "No comparable prior filing. Year-over-year changes are unavailable.",
            )
        )
    if f.get("conflicting_facts"):
        notes.append(
            (
                "已排除冲突金额，请先核对原文。",
                "Conflicting amounts excluded. Reconcile the filing first.",
            )
        )
    if f.get("changed_comparatives"):
        notes.append(
            (
                "本期年报修订了部分上期数字。",
                "Some comparative figures were revised in the current filing.",
            )
        )
    if f.get("entity_type") == "bank":
        if a.get("annual_screen", {}).get("regulatory"):
            notes.append(
                (
                    "已匹配同一控股公司的 FR Y-9C 资本比率。流动性与适用监管要求仍需另查。",
                    "Matched FR Y-9C capital ratios for this holding company. Review liquidity and applicable requirements separately.",
                )
            )
            return notes
        notes.append(
            (
                "银行指标取自合并年报。需另查监管资本与流动性披露，普通企业基准不适用。",
                "These are consolidated bank screens. Check regulatory capital and liquidity separately. Corporate peers are excluded.",
            )
        )
        return notes
    if f.get("entity_type") == "financial_institution":
        notes.append(
            (
                "金融机构的负债结构特殊，请结合行业监管指标判断。",
                "Check sector-specific capital and liquidity requirements for financial institutions.",
            )
        )
    equity = metrics["roe"]["inputs"]["equity_basis"]
    if equity is not None and equity <= 0:
        notes.append(
            (
                "权益基数非正，净资产收益率不宜用于盈利比较。",
                "Non-positive equity basis. ROE is unsuitable for profitability comparisons.",
            )
        )
    if (record["inputs"]["current"].get("shareholder_equity") or 0) < 0:
        notes.append(
            (
                "股东权益为负，负的债务权益比不能说明杠杆低。",
                "Negative equity makes debt to equity unsuitable for leverage comparisons.",
            )
        )
    for key, zh, en in [
        (
            "current_ratio",
            "缺少可用的流动比率，无法判断短期覆盖。",
            "Current ratio unavailable. Check short-term coverage.",
        ),
        (
            "debt_to_assets",
            "无法计算有息债务占比，请核对借款和总资产。",
            "Debt ratio unavailable. Check borrowings and total assets.",
        ),
        (
            "free_cash_flow",
            "自由现金流不可用，请核对经营现金流和资本支出。",
            "Free cash flow unavailable. Check operating cash flow and capital spending.",
        ),
    ]:
        if metrics[key]["value"] is None:
            if key == "debt_to_assets" and any(
                "total_liabilities" in q.get("bound_inputs", [])
                for q in a.get("annual_screen", {}).get("checks", [])
            ):
                zh = "资产负债表勾稽一致，全部负债占资产的比例低于 50%。有息债务的精确占比仍未知。"
                en = "The balance sheet reconciles. Even total liabilities are below 50% of assets. The exact debt ratio is unknown."
            elif key == "debt_to_assets" and any(
                q["metric"] == key and q.get("bound_inputs")
                for q in a.get("annual_screen", {}).get("checks", [])
            ):
                zh = "短期借款未单列。即使将全部流动负债加到长期债务上，也未超过资产的 50%。实际债务占比仍未知。"
                en = "Short borrowings unavailable. Even term debt plus all current liabilities stays within 50% of assets. The exact ratio is unknown."
            notes.append((zh, en))
    return notes


def changes(record, prior):
    inputs = record["inputs"]
    previous = inputs["previous"] or {}
    metrics = record["assessment"]["metrics"]
    result = []
    # Show direction separately from the rule. A rising ratio may still trigger.
    before, after = prior["current_ratio"].value, metrics["current_ratio"]["value"]
    if before is not None and after is not None and f"{before:.2f}" != f"{after:.2f}":
        verb, action = ("升至", "rose") if after > before else ("降至", "fell")
        cn = f"流动比率从 {before:.2f} {verb} {after:.2f} 倍"
        en = f"Current ratio {action} from {before:.2f}x to {after:.2f}x"
        limits = [
            float(evidence.split(" < ")[1])
            for r in record["assessment"]["triggered_rules"]
            if r["rule_id"] in {"LIQ_001", "LIQ_002"}
            for evidence in r["evidence"]
            if evidence.startswith("current_ratio=") and " < " in evidence
        ]
        if limits and round(after, 2) < min(limits):
            cn += f"，低于 {min(limits):g} 倍提示线"
            en += f", below the {min(limits):g}x screen"
        old_capital = prior["working_capital"].value
        capital = metrics["working_capital"]["value"]
        if (
            old_capital is not None
            and capital is not None
            and old_capital < 0 < capital
        ):
            cn += "。营运资金由负转正"
            en += ". Working capital turned positive"
        result.append((cn + "。", en + "."))
    for key, cn, en in [
        ("net_income", "净利润", "Net income"),
        ("operating_cash_flow", "经营现金流", "Operating cash flow"),
    ]:
        now, old = inputs["current"].get(key), previous.get(key)
        if now is None or old is None:
            continue
        if old <= 0 or now <= 0:
            if old < 0 < now:
                label = "扭亏为盈" if key == "net_income" else "由负转正"
                desc = "turned positive"
            elif old > 0 > now:
                label, desc = "由正转负", "turned negative"
            else:
                label, desc = (
                    ("增加", "increased")
                    if now > old
                    else ("减少", "decreased")
                    if now < old
                    else ("持平", "was unchanged")
                )
            result.append(
                (
                    f"{cn}{label}（{old / 1e6:,.2f} → {now / 1e6:,.2f} 百万美元）",
                    f"{en} {desc} ({old / 1e6:,.2f} to {now / 1e6:,.2f} USD m)",
                )
            )
        else:
            growth = metrics[key + "_growth"]["value"]
            if growth is not None:
                result.append(
                    (f"{cn}同比 {growth:+.1%}", f"{en} {growth:+.1%} year over year")
                )
    return result


def overview(current, previous, metrics, old, extra=(), *, bank=False):
    rows = []
    base = (
        "revenue",
        "net_income",
        "operating_cash_flow",
        "capital_expenditure",
        "free_cash_flow",
        "current_assets",
        "current_liabilities",
        "working_capital",
        "total_debt",
        "current_ratio",
        "debt_to_assets",
        "gross_margin",
        "operating_margin",
        "net_margin",
        "receivable_days",
        "inventory_days",
    )
    if bank:
        extra = ()
        base = (
            "deposits",
            "loans_net",
            "loan_allowance",
            "net_interest",
            "total_assets",
            "shareholder_equity",
            "net_income",
        )
    for key in dict.fromkeys((*extra, *base)):
        a, b = (
            (metrics[key]["value"], old[key].value)
            if key in metrics
            else (current.get(key), (previous or {}).get(key))
        )
        # With two filings only the current period has an opening balance.
        # A prior closing-balance proxy would create a spurious change in days.
        if key.endswith("_days") or key in {"roa", "roe", "cash_conversion_cycle"}:
            b = None
        if a is None:
            continue
        unit = (
            "pp"
            if key.endswith("_margin")
            or key in {"debt_to_assets", "liabilities_to_assets", "roa", "roe"}
            else "x"
            if key
            in {
                "current_ratio",
                "cash_ratio",
                "quick_ratio",
                "interest_coverage",
                "debt_to_equity",
                "cfo_to_net_income",
                "debt_to_ebitda",
            }
            else "days"
            if key.endswith("days") or key == "cash_conversion_cycle"
            else "USD m"
        )
        scale = 100 if unit == "pp" else 1e-6 if unit == "USD m" else 1

        def fmt(x, delta=False, unit=unit, scale=scale):
            if x is None:
                return "—"
            suffix = ("%" if not delta else " pp") if unit == "pp" else " " + unit
            return (
                f"{x * scale:+,.2f}" + suffix if delta else f"{x * scale:,.2f}" + suffix
            )

        rows.append(
            [
                key.replace("_", " ").capitalize(),
                fmt(a),
                fmt(b),
                fmt(a - b if b is not None else None, True),
            ]
        )
    return rows


def attach_brief(record):
    a, inputs = record["assessment"], record["inputs"]
    priorities, others = ordered_questions(a["triggered_rules"])
    current, previous = inputs["current"], inputs["previous"] or {}
    prior = calculate_metrics(previous, int(record["filing"]["period"][:4]) - 1)
    # Growth is expandable on the corresponding base row. Turnover deltas
    # need distinct rows because both periods must use closing balances.
    extra = list(dict.fromkeys(k for q in priorities for k in q["keys"]))
    closing = [k for k in extra if k.endswith(("_days_change", "_cycle_change"))]
    regular = [
        k.removesuffix("_growth").removesuffix("_change")
        for k in extra
        if k not in closing
    ]
    special = []
    notes = review_notes(record)
    if closing:
        ending = calculate_metrics(current, int(record["filing"]["period"][:4]))
        notes.append(
            (
                "周转变化按两期期末余额比较，概览中的日常周转指标优先使用平均余额。",
                "Turnover changes compare closing balances. Other turnover rows use averages when available.",
            )
        )
        for k in closing:
            base = k.removesuffix("_change")
            now, old = ending[base].value, prior[base].value
            if now is not None and old is not None:
                special.append(
                    [
                        k.replace("_", " ").capitalize(),
                        f"{now:,.2f} days",
                        f"{old:,.2f} days",
                        f"{now - old:+,.2f} days",
                    ]
                )
    for model in a.get("models", []):
        key = MODEL_METRIC_NAMES.get(model["name"])
        value = model["output"]
        if model["name"] == "Ohlson O-Score":
            key, value = (
                "ohlson_probability",
                model["derived_outputs"].get("probability"),
            )
        if key in extra and value is not None:
            special.append(
                [key.replace("_", " ").capitalize(), format(value, ".5g"), "—", "—"]
            )
    record["overview"] = special + overview(
        current,
        previous,
        a["metrics"],
        prior,
        regular,
        bank=inputs.get("entity_type") == "bank",
    )
    record["brief"] = {
        "checks": a["annual_screen"]["checks"]
        if "annual_screen" in a
        else annual_checks(inputs, record["filing"]["period"]),
        "priorities": priorities,
        "others": others,
        "notes": notes,
        "changes": []
        if inputs.get("entity_type") == "bank"
        else changes(record, prior),
    }
    return record
