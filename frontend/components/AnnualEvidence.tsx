"use client";
import {
  basisKey,
  ratioExample,
  rowKey,
  comparisonSources,
  ruleEvidence,
  type AnnualReport as Report,
  type Question,
} from "../lib/annual.mjs";
import { useLanguage } from "./Language";
import type { Saved } from "./AnnualReport";

const names: Record<string, string> = {
  revenue: "营业收入",
  bank_net_loans_to_deposits: "贷款净额 / 存款",
  bank_deposit_yoy: "存款同比",
  bank_interest_yoy: "净利息收入同比",
  bank_return_on_assets: "平均资产回报率",
  bank_equity_delta: "权益占比变化",
  bank_allowance_delta: "贷款损失准备占比变化",
  deposits: "存款",
  net_interest: "净利息收入",
  loans_net: "贷款净额",
  loan_allowance: "贷款损失准备",
  mean: "平均值",
  net_income: "净利润",
  operating_cash_flow: "经营现金流",
  capital_expenditure: "资本支出",
  free_cash_flow: "自由现金流",
  current_assets: "流动资产",
  current_liabilities: "流动负债",
  working_capital: "营运资金",
  total_debt: "有息债务",
  current_ratio: "流动比率",
  debt_to_assets: "有息债务占总资产比",
  gross_margin: "毛利率",
  operating_margin: "营业利润率",
  net_margin: "净利率",
  receivable_days: "应收账款周转天数",
  inventory_days: "存货周转天数",
  cash: "现金及现金等价物",
  cash_ratio: "现金比率",
  debt_to_equity: "债务权益比",
  quick_ratio: "速动比率",
  liabilities_to_assets: "总负债占资产比",
  inventory: "存货",
  total_liabilities: "总负债",
  total_assets: "总资产",
  shareholder_equity: "股东权益",
  short_term_debt: "短期借款",
  accounts_receivable: "应收账款",
  cfo_to_net_income: "经营现金流与净利润之比",
  roa: "总资产收益率",
  roe: "净资产收益率",
  interest_coverage: "利息保障倍数",
  debt_to_ebitda: "债务与 EBITDA 之比",
  fcf_margin: "自由现金流率",
  cash_conversion_cycle: "现金周转周期",
  revenue_growth: "营收增幅",
  operating_income: "营业利润",
  interest_expense: "利息支出",
  gross_profit: "毛利润",
  average_total_assets: "平均总资产",
  average_accounts_receivable: "平均应收账款",
  average_inventory: "平均存货",
  COGS: "营业成本",
  abs: "绝对值",
  term_debt: "长期债务合计",
  commercial_paper: "商业票据",
  borrowings: "短期借款",
  long_term_debt: "非流动长期债务",
  current_maturities: "一年内到期的长期债务",
  cost_of_revenue: "营业成本",
  ebitda: "EBITDA",
  inventory_days_change: "存货周转天数（期末）",
  receivable_days_change: "回款天数（期末）",
  cash_conversion_cycle_change: "现金周转周期（期末）",
  beneish_m_score: "Beneish M 得分",
  piotroski_f_score: "Piotroski F 得分",
  altman_z_score: "Altman Z 得分",
  ohlson_probability: "Ohlson 模型输出",
};
export function label(key: string, zh: boolean): string {
  if (key.startsWith("prior_"))
    return (zh ? "上期" : "Prior ") + label(key.slice(6), zh);
  const en = key.replaceAll("_", " ");
  return zh ? (names[key] ?? en) : en.charAt(0).toUpperCase() + en.slice(1);
}
function local(text: string, zh: boolean) {
  if (!zh) return text;
  return text
    .replace(/\b[a-zA-Z_]+\b/g, (k) => label(k, true))
    .replaceAll(" days", " 天")
    .replaceAll(" pp", " 个百分点")
    .replaceAll(" x", " 倍")
    .replaceAll("USD m", "百万美元");
}

const models: Record<string, string> = {
  beneish_m_score: "Beneish M-Score",
  piotroski_f_score: "Piotroski F-Score",
  altman_z_score: "Altman Z-Score",
  ohlson_probability: "Ohlson O-Score",
};
export function Basis({
  r,
  k: raw,
  compare,
}: {
  r: Report;
  k: string;
  compare: boolean;
}) {
  const { zh, t } = useLanguage();
  const model = r.assessment.models.find((x) => x.name === models[raw]);
  if (model)
    return (
      <div className="basis">
        <b>{model.name}</b>
        <p>{model.formula}</p>
        <p>
          {model.applicability} · {model.interpretation}
        </p>
        {Object.entries(model.inputs).map(([k, v]) => (
          <small key={k}>
            {k} · {String(v ?? "—")}
          </small>
        ))}
      </div>
    );
  const k = basisKey(raw);
  const closing = k !== raw;
  const facts = comparisonSources(r, k, compare);
  const m = r.assessment.metrics[k],
    growth = r.assessment.metrics[k + "_growth"]?.value;
  const example = !closing && ratioExample(m);
  return (
    <div className="basis">
      {closing && (
        <p>
          {t(
            "本行按两期期末余额计算变化。",
            "This change uses closing balances in both periods.",
          )}
        </p>
      )}
      {m && (
        <p>
          {local(
            closing ? m.formula.replaceAll("average_", "ending_") : m.formula,
            zh,
          )}
        </p>
      )}
      {example && (
        <p>
          <small>
            {r.filing.period} ·{" "}
            {example.millions
              ? t("百万美元", "USD millions")
              : t("美元", "USD")}
          </small>
          <b>
            {example.numbers} ≈ {example.value}
          </b>
        </p>
      )}
      {growth != null && compare && (
        <p>
          {t("同比", "Year over year")} {(growth * 100).toFixed(1)}%
        </p>
      )}
      {(k === "total_debt" || m?.inputs.total_debt != null) &&
        r.filing.derivations
          .filter((x) => x.includes("debt"))
          .map((x) => <small key={x}>{local(x, zh)}</small>)}
      {!facts.length && (
        <p>
          {t(
            "未找到可匹配的原始金额，请核对年报。",
            "No matching source amount. Check the original filing.",
          )}
        </p>
      )}
      {facts.map((v, i) => (
        <div className="fact" key={i}>
          <time>{v.end}</time>
          <b>
            {v.amount.toLocaleString("en-US", { maximumFractionDigits: 10 })}{" "}
            {v.unit}
          </b>
          <a href={v.url} target="_blank" rel="noreferrer">
            {v.concept} ↗
          </a>
          <small>
            {v.context
              ? "Inline XBRL · " + v.context
              : t("SEC 数据，未与原文匹配", "SEC Company Facts · unmatched")}
          </small>
        </div>
      ))}
    </div>
  );
}

export function Finding({ r, q }: { r: Report; q: Question }) {
  const { zh, t } = useLanguage();
  const rule = r.assessment.triggered_rules.find((x) => x.rule_id === q.id)!;
  const keys = [...new Set(q.keys.map(rowKey))];
  const lead = r.overview.find(
    ([name]) => name.toLowerCase().replaceAll(" ", "_") === keys[0],
  );
  const trend =
    lead && lead[2] !== "—"
      ? local(lead[2] + " → " + lead[1], zh)
      : lead
        ? local(lead[1], zh)
        : null;
  const direction =
    lead && lead[1] !== lead[2] && lead[2] !== "—"
      ? lead[3].startsWith("+")
        ? t("上升", "Up")
        : lead[3].startsWith("-")
          ? t("下降", "Down")
          : null
      : null;
  return (
    <details className="finding" id={"finding-" + q.id}>
      <summary>
        <strong>{zh ? q.zh : rule.rationale}</strong>
        {trend && (
          <span>
            {label(keys[0], zh)}
            {direction && " · " + direction}　{trend}
          </span>
        )}
        <span className="next">{t(...q.next)}</span>
        <b>{t("核对依据", "Check evidence")}</b>
      </summary>
      <div className="proof">
        <p>
          {q.id} · {t("项目筛查条件", "Screening conditions")}
        </p>
        {rule.evidence.map((item, i) => {
          const condition = ruleEvidence([item]);
          const field = q.keys[i];
          return (
            <div key={item}>
              <code>
                {zh && names[field]
                  ? condition.replace(field.replaceAll("_", " "), names[field])
                  : condition}
              </code>
            </div>
          );
        })}
        {keys.map((k) => {
          const row = r.overview.find(
            (x) => x[0].toLowerCase().replaceAll(" ", "_") === k,
          );
          if (
            !r.assessment.metrics[basisKey(k)] &&
            r.inputs.current[k] == null &&
            !models[k]
          )
            return null;
          return (
            <Basis
              key={k}
              r={r}
              k={k}
              compare={
                k.endsWith("_change") ||
                q.keys.includes(k + "_growth") ||
                q.keys.includes(k + "_change") ||
                (!!row && row[2] !== "—")
              }
            />
          );
        })}
        {rule.source_refs.length > 0 && (
          <details className="sourceText">
            <summary>{t("规则引用的原文", "Original rule references")}</summary>
            {rule.source_refs.map((v, i) => (
              <p key={i}>
                {v.period || t("文本块 ", "Block ") + v.page} · {v.source_text}{" "}
                · {v.verification_status}
              </p>
            ))}
          </details>
        )}
        {!!q.related.length && (
          <small>
            {t("同组提示已合并", "Grouped signals")} · {q.related.join(", ")}
          </small>
        )}
        <a href={r.filing.url} target="_blank" rel="noreferrer">
          {t("打开年报原文", "Open original filing")} ↗
        </a>
      </div>
    </details>
  );
}

export function Recent({
  current,
  history,
  open,
  clear,
  busy,
}: {
  current: Saved;
  history: Saved[];
  open: (s: Saved) => void;
  clear: () => void;
  busy: boolean;
}) {
  const { t, zh } = useLanguage();
  const distinct = [current, ...history].filter(
    (s, i, all) =>
      all.findIndex(
        (x) => x.report.filing.snapshot === s.report.filing.snapshot,
      ) === i,
  );
  const reports = distinct.map((s) => s.report);
  const keys = [
    "revenue",
    "net_income",
    "operating_cash_flow",
    "current_ratio",
    "debt_to_assets",
    "operating_margin",
  ];
  function title(r: Report) {
    return (r.filing.ticker || r.assessment.company) + " · " + r.filing.period;
  }
  return (
    <details className="appendix">
      <summary>
        {t("本页历史与对照", "Recent reports and comparisons")} (
        {history.length + 1})
      </summary>
      <p>
        {t(
          "仅在本页保留最近四份报告。金额为百万美元。请核对报告期与行业差异。",
          "Up to four reports in this page only. USD millions. Check dates and industry differences.",
        )}
      </p>
      {reports.length > 1 && (
        <div className="historyTable" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>{t("指标", "Indicator")}</th>
                {reports.map((r) => (
                  <th key={r.id}>{title(r)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {keys.map((k) => {
                const cells = reports.map(
                  (r) =>
                    r.overview.find(
                      ([name]) => name.toLowerCase().replaceAll(" ", "_") === k,
                    )?.[1],
                );
                if (!cells.some(Boolean)) return null;
                return (
                  <tr key={k}>
                    <th>{label(k, zh)}</th>
                    {cells.map((v, i) => (
                      <td key={i}>{local(v ?? "—", zh)}</td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="inline">
        {history.map((x) => (
          <button key={x.report.id} disabled={busy} onClick={() => open(x)}>
            {t("打开", "Open")} {title(x.report)} ·{" "}
            {x.report.filing.model === "disabled"
              ? t("基础", "Basic")
              : x.report.filing.model}
          </button>
        ))}
        <button onClick={clear} disabled={busy}>
          {t("清除历史，保留当前报告", "Clear history, keep current")}
        </button>
      </div>
    </details>
  );
}

export function Comparison({ r }: { r: Report }) {
  const { zh, t } = useLanguage();
  return (
    <section className="comparison">
      <h3>{t("两期财务对照", "Financial comparison")}</h3>
      <p className="fine">
        {t(
          "金额为百万美元。展开查看原始金额。横线表示缺失或不可比。",
          "USD millions. Expand to see underlying amounts. A dash means unavailable or not comparable.",
        )}
      </p>
      <div className="gridLine headings">
        <span>{t("指标", "Indicator")}</span>
        <span>{r.filing.period}</span>
        <span>{r.filing.previous?.period || "—"}</span>
        <span>{t("变化", "Change")}</span>
      </div>
      {r.overview.map(([name, now, prior, delta]) => {
        const k = name.toLowerCase().replaceAll(" ", "_");
        return (
          <details key={k}>
            <summary className="gridLine">
              <b>{label(k, zh)}</b>
              {[now, prior, delta].map((v, i) => (
                <span key={i}>
                  <small>
                    {
                      [
                        r.filing.period,
                        r.filing.previous?.period || t("上期", "Prior"),
                        t("变化", "Change"),
                      ][i]
                    }
                  </small>
                  {local(v.replace(" USD m", ""), zh)}
                </span>
              ))}
            </summary>
            <Basis r={r} k={k} compare={prior !== "—"} />
          </details>
        );
      })}
    </section>
  );
}
