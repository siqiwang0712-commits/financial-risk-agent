"use client";
import { useId, useState, type ReactNode } from "react";
import {
  liquidityStress,
  screenNumber,
  type AnnualReport,
  type Screen,
} from "../lib/annual.mjs";
import { Basis, label } from "./AnnualEvidence";
import { useLanguage } from "./Language";

function CoverageChart({ start, cut }: { start: number; cut: number }) {
  const id = useId();
  const y = (v: number) => 100 - (86 * v) / Math.max(1, start);
  const x = 8 + 3.32 * cut;
  const marker = y(start * (1 - cut / 100));
  return (
    <svg className="coveragePlot" viewBox="0 0 380 124" aria-hidden="true">
      <defs>
        <linearGradient id={id} x2="0" y2="1">
          <stop stopColor="#51e7ce" stopOpacity=".38" />
          <stop offset="1" stopColor="#51e7ce" stopOpacity=".02" />
        </linearGradient>
      </defs>
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i}>
          <path
            d={`M${8 + i * 83} 6V100 M8 ${100 - 21.5 * i}H340`}
            stroke="#d4f6ff"
            strokeOpacity=".14"
          />
          <text
            x={8 + i * 83}
            y="119"
            textAnchor={i === 0 ? "start" : "middle"}
          >
            {i * 25}%
          </text>
        </g>
      ))}
      <path d={`M8 ${y(start)}L340 100H8Z`} fill={`url(#${id})`} />
      <path stroke="#f3bd78" strokeDasharray="5 4" d={`M8 ${y(1)}H340`} />
      <text x="351" y={y(1) + 4} style={{ fill: "#f3bd78" }}>
        1×
      </text>
      <path
        fill="none"
        stroke="#50e6cf"
        strokeWidth="2.2"
        d={`M8 ${y(start)}L340 100`}
      />
      <path stroke="white" strokeDasharray="2 3" d={`M${x} ${marker}V100`} />
      <circle cx={x} cy={marker} r="8" fill="#fff" opacity=".18" />
      <circle cx={x} cy={marker} r="4" fill="#fff" />
    </svg>
  );
}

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
      <CoverageChart start={assets! / liabilities!} cut={cut} />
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
  const bound = q.bound_inputs?.includes("cash")
    ? t(
        "仅现金及现金等价物和流动应收账款净额就足以覆盖速动比率门槛。存货及精确速动比率仍未知。",
        "Cash, cash equivalents and net current receivables alone cover the quick ratio threshold. Inventory and the exact ratio remain unknown.",
      )
    : q.bound_inputs?.includes("total_liabilities")
    ? t(
        "总资产等于总负债加权益。即使将全部负债计作有息债务也未越线，精确占比仍未知。",
        "Assets equal liabilities plus equity. Even all liabilities stay below the limit. The exact debt ratio remains unknown.",
      )
    : q.bound_inputs
    ? t(
        "按短期借款包含在流动负债内的口径，将全部流动负债计入上限，即使重复计入到期部分也未越线。实际有息债务仍待核实。",
        "Assuming current borrowings sit within current liabilities, even adding all current liabilities to term debt stays under the limit. Actual debt remains unknown.",
      )
    : q.metric === "free_cash_flow"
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
    q.bound_inputs ??
    (q.basis === "exact"
      ? [q.metric]
      : !sign && !q.if_above
        ? []
        : q.metric === "free_cash_flow"
          ? ["operating_cash_flow"]
          : q.metric === "quick_ratio"
            ? ["current_ratio"]
            : ["term_debt", "total_assets"]);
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
  const bank = r.inputs.entity_type === "bank";
  const answered = rows.filter((q) => q.status !== "open").length;
  const alerts = rows.filter((q) => q.status === "alert").length;
  const liquid = rows.some(
    (q) => q.metric === "current_ratio" && q.basis === "exact",
  );
  return (
    <div id="checks" className="checkGrid">
      <section className="checks">
        <div className="spotTop">
          <h3>
            {bank
              ? t("银行专项核验", "Bank diagnostics")
              : t("财务核验", "Financial checks")}{" "}
            · {answered}/{rows.length}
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
            bank
              ? "展开查看两期金额与公式。pp 表示百分点。"
              : "分子统计已有答案的项目，包含触发项。展开查看金额与界限。",
            bank
              ? "Expand for inputs. pp denotes percentage points."
              : "Answered checks include alerts. Expand for sources and bounds.",
          )}
        </small>
      </section>
      {bank && (
        <Funding
          key={r.id}
          ratio={
            rows.find((q) => q.metric === "bank_net_loans_to_deposits")?.value
          }
        />
      )}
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

function Funding({ ratio }: { ratio?: number | null }) {
  const { t } = useLanguage();
  const [runoff, setRunoff] = useState(0);
  if (ratio == null) return null;
  const stressed = (100 * ratio) / (1 - runoff / 100);
  return (
    <section className="stress">
      <div className="spotTop">
        <b>{t("存款流失情景", "Deposit runoff")}</b>
        <span>{t("银行压力测试", "Bank stress test")}</span>
      </div>
      <h3>
        {ratio >= 1
          ? t("贷款净额已达到存款余额", "Net loans already reach deposits")
          : t(
              `存款减少 ${((1 - ratio) * 100).toFixed(2)}% 时，余额将与贷款净额持平`,
              `A ${((1 - ratio) * 100).toFixed(2)}% decline brings deposits level with net loans`,
            )}
      </h3>
      <output aria-live="polite">
        <strong>{stressed.toFixed(2)}%</strong>
        <span>{t("贷款净额 / 存款", "Net loans / deposits")}</span>
      </output>
      <label>
        {t("存款减少", "Deposit decline")} <b>{runoff}%</b>
        <input
          type="range"
          min={0}
          max={90}
          value={runoff}
          onChange={(e) => setRunoff(e.target.valueAsNumber)}
        />
      </label>
      <div className="stressActions">
        {[0, 10, 25, 50].map((n) => (
          <button
            key={n}
            aria-pressed={n === runoff}
            onClick={() => setRunoff(n)}
          >
            {n ? "−" + n + "%" : t("原始值", "Reported")}
          </button>
        ))}
      </div>
      <small>
        {t(
          "仅改变存款余额，贷款净额不变。此情景不能估算监管流动性覆盖率，也不改变报告。",
          "Net loans stay fixed. This scenario cannot measure regulatory liquidity coverage and leaves the report unchanged.",
        )}
      </small>
    </section>
  );
}

export function PeerRanks({ r }: { r: AnnualReport }) {
  const { t, zh } = useLanguage();
  const ref = r.assessment.annual_screen?.peers;
  if (!ref || !Object.keys(ref.metrics).length) return null;
  return (
    <section className="peers">
      <h3>{t("行业位置", "Industry percentiles")}</h3>
      <small>
        {ref.sector?.replaceAll("_", " ")} · {t("截至", "Through")} {ref.as_of}
      </small>
      {Object.entries(ref.metrics).map(([key, x]) => {
        const q = r.brief.checks?.find((q) => q.metric === key);
        if (!q || x.rank == null) return null;
        const outside =
          x.bounds &&
          q.value != null &&
          (q.value < x.bounds[0] || q.value > x.bounds[1]);
        return (
          <div className="peer" key={key}>
            <div className="spotTop">
              <b>{label(key, zh)}</b>
              <b>P{(x.rank * 100).toFixed(1)}</b>
            </div>
            <div className="track" aria-hidden>
              <i style={{ left: x.rank * 100 + "%" }} />
            </div>
            <small>
              {t("中位数", "Median")} {screenNumber(q, x.median)} · n = {x.n}{" "}
              {!x.bounds &&
                t("· 样本有限，仅作描述", "· Small sample, descriptive only")}
              {outside && t("· 超出参考范围", "· Outside range")}
            </small>
          </div>
        );
      })}
      <small>
        {t(
          "按 SIC 大类比较，排除本公司。百分位只表示指标位置，不能衡量违约风险。",
          "Broad SIC division, excluding this issuer. Ranks describe values only and cannot measure default risk.",
        )}
      </small>
    </section>
  );
}
