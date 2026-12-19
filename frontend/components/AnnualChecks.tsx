"use client";
import { useState, type ReactNode } from "react";
import {
  liquidityStress,
  screenNumber,
  type AnnualReport,
  type Screen,
} from "../lib/annual.mjs";
import { Basis, label } from "./AnnualEvidence";
import { useLanguage } from "./Language";

export function LiquidityStress({
  assets,
  liabilities,
  title,
  children,
}: {
  assets: number | null;
  liabilities: number | null;
  title: string;
  children?: ReactNode;
}) {
  const { t } = useLanguage();
  const [cut, setCut] = useState(0);
  const result = liquidityStress(assets, liabilities, cut);
  if (!result) return null;
  const { ratio, boundary, balance } = result;
  const gap = Math.abs(balance / 1e6).toLocaleString("en-US", {
    maximumFractionDigits: 2,
  });
  const rounded = ratio.toFixed(3);
  const coverage =
    rounded === "1.000" && balance !== 0
      ? balance < 0
        ? "<1.000"
        : ">1.000"
      : rounded;
  const amount = balance && gap === "0" ? "<0.01" : gap;
  return (
    <section className="stress">
      <div className="spotTop">
        <b>{title}</b>
        <span>{t("压力测试", "Stress test")}</span>
      </div>
      <h3>
        {boundary == null
          ? t(
              "流动资产已低于流动负债",
              "Current liabilities already exceed current assets",
            )
          : t(
              `流动资产折减约 ${boundary.toFixed(2)}% 即触及 1 倍覆盖线`,
              `A ${boundary.toFixed(2)}% haircut brings coverage to 1×`,
            )}
      </h3>
      <output aria-live="polite">
        <strong>{coverage}×</strong>
        <span>
          {balance < 0 ? t("缺口", "Shortfall") : t("余量", "Surplus")} ·{" "}
          {amount} {t("百万美元", "USD m")}
        </span>
      </output>
      <label>
        {t("流动资产折减", "Current asset haircut")} <b>{cut.toFixed(1)}%</b>
        <input
          type="range"
          min="0"
          max="100"
          step="0.1"
          value={cut}
          onChange={(e) => setCut(e.target.valueAsNumber)}
        />
      </label>
      <div className="stressActions">
        {[0, 5, 10, 25].map((n) => (
          <button key={n} aria-pressed={cut === n} onClick={() => setCut(n)}>
            {n === 0 ? t("原始值", "Reported") : "−" + n + "%"}
          </button>
        ))}
      </div>
      <small>
        {t(
          "假设流动负债不变。模拟值仅在此显示，报告和决策保持原样。",
          "Current liabilities stay fixed. This scenario leaves the report and decision unchanged.",
        )}
      </small>
      {children}
    </section>
  );
}

function Check({ r, q }: { r: AnnualReport; q: Screen }) {
  const { t, zh } = useLanguage();
  const sign = q.basis === "lower" ? "≥ " : q.basis === "upper" ? "≤ " : "";
  const meaning = {
    alert: t("触发", "Triggered"),
    clear: t("未触发", "Not triggered"),
    open: t("待补证", "Open"),
  };
  const bound =
    q.metric === "free_cash_flow"
      ? t(
          "扣除资本支出后，自由现金流不会高于经营现金流。",
          "Free cash flow cannot exceed operating cash flow after deducting capital spending.",
        )
      : q.metric === "quick_ratio"
        ? t(
            "存货非负时，速动比率不会高于流动比率。",
            "With nonnegative inventory, the quick ratio cannot exceed the current ratio.",
          )
        : t(
            "短期借款非负时，仅长期债务就足以触发此项。",
            "Term debt alone crosses this threshold if short borrowings are nonnegative.",
          );
  const proof =
    q.basis === "exact"
      ? [q.metric]
      : !sign && !q.if_above
        ? []
        : q.metric === "free_cash_flow"
          ? ["operating_cash_flow"]
          : q.metric === "quick_ratio"
            ? ["current_ratio"]
            : ["term_debt", "total_assets"];
  return (
    <details className="check" data-status={q.status}>
      <summary>
        <span>{label(q.metric, zh)}</span>
        <b>
          {sign}
          {screenNumber(q, q.value)}
        </b>
        <span>{meaning[q.status]}</span>
      </summary>
      <p>
        {q.rule} · {t("触发条件", "Trigger")} {q.operator}{" "}
        {screenNumber(q, q.threshold)}
        {q.metric === "free_cash_flow" && t("（百万美元）", " (USD millions)")}
      </p>
      {sign && <p>{bound}</p>}
      {!!q.missing.length && (
        <p>
          {t("精确计算还需核实", "Check for an exact value")} ·{" "}
          {q.missing.map((k) => label(k, zh)).join(" / ")}
        </p>
      )}
      {q.if_above && q.crossing_usd != null && (
        <p className="crossing">
          {label(q.if_above, zh)} {t("的绝对值超过", "in magnitude above")}{" "}
          {q.crossing_usd.toLocaleString("en-US", {
            maximumFractionDigits: 12,
          })}{" "}
          {t(
            "美元才会触发。此为临界值，实际金额待核。",
            "USD would trigger this check. The amount remains unknown.",
          )}
        </p>
      )}
      {proof.map((k) => (
        <Basis key={k} r={r} k={k} compare={false} />
      ))}
    </details>
  );
}

export function AnnualChecks({ r }: { r: AnnualReport }) {
  const { t } = useLanguage();
  const rows = r.brief.checks;
  if (!rows?.length) return null;
  const answered = rows.filter((q) => q.status !== "open").length;
  const alerts = rows.filter((q) => q.status === "alert").length;
  const liquid = rows.some(
    (q) => q.metric === "current_ratio" && q.basis === "exact",
  );
  return (
    <div className="checkGrid">
      <section className="checks">
        <div className="spotTop">
          <h3>
            {t("财务核验", "Financial checks")} · {answered}/{rows.length}
          </h3>
          <small>
            {alerts} {t("项触发", "triggered")} · {rows.length - answered}{" "}
            {t("项待补证", "open")}
          </small>
        </div>
        {rows.map((q) => (
          <Check key={q.rule} r={r} q={q} />
        ))}
        <small>
          {t(
            "展开查看规则和原始金额。≥ 或 ≤ 表示可证明的界限。",
            "Expand for rules and sources. ≥ or ≤ marks a bound.",
          )}
        </small>
      </section>
      {liquid && (
        <LiquidityStress
          key={r.id}
          assets={r.inputs.current.current_assets}
          liabilities={r.inputs.current.current_liabilities}
          title={t("短期偿付能力", "Liquidity")}
        />
      )}
    </div>
  );
}
