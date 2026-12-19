"use client";
import { useState } from "react";
import type { AnnualReport } from "../lib/annual.mjs";
import results from "../lib/validation.json";
import { source } from "../lib/project";
import { useLanguage } from "./Language";

const study = source + "research/annual_panel/README.md";

export function Validation() {
  const { t } = useLanguage();
  const [selected, set] = useState(0);
  const {
    test,
    paired,
    exposed_e4_late: legacy,
    complete_components: complete,
  } = results;
  const groups = [
    [t("留出组", "Holdout"), test, test.linear],
    [t("同组规则对照", "Paired rules"), paired, paired.rules],
    [t("原 E4 样本", "Prior E4"), legacy, legacy.rules],
    [t("五项齐全", "All components"), complete, complete.linear],
  ] as const;
  const [, sample, baseline] = groups[selected];
  const rules = selected === 1 || selected === 2;
  const total = Object.values(results.labels.test).reduce((a, b) => a + b, 0);
  return (
    <section className="validation" id="validation">
      <div className="spotTop">
        <div>
          <div className="eyebrow">RESEARCH　/　12M</div>
          <h2>
            {t(
              "一年后，哪些公司财务状况恶化？",
              "Which companies deteriorated over the next year?",
            )}
          </h2>
        </div>
        <a href={study}>
          {t("查看研究设计与原始结果", "Methods and results")} ↗
        </a>
      </div>
      <div className="validateGrid">
        <div>
          <div
            className="switcher"
            role="group"
            aria-label={t("验证样本", "Evaluation sample")}
          >
            {groups.map(([label], i) => (
              <button
                key={i}
                aria-pressed={i === selected}
                onClick={() => set(i)}
              >
                {label}
              </button>
            ))}
          </div>
          <div aria-live="polite">
            <p>
              {selected === 2
                ? t(
                    "已用于开发的历史样本，仅作回放。",
                    "Previously exposed E4 sample. Replay only.",
                  )
                : selected === 1
                  ? t(
                      "仅保留原规则也能评分的留出企业。",
                      "Holdout issuers with a score from both methods.",
                    )
                  : selected === 3
                    ? t(
                        "仅保留五项结局指标均可观测的企业。",
                        "Holdout issuers with all five outcome components observed.",
                      )
                    : t(
                        "企业和申报时间均与训练组分离。",
                        "Issuers and filing dates are separate from training.",
                      )}{" "}
              {sample.n} {t("家企业", "issuers")} · {sample.events}{" "}
              {t("例恶化", "events")}
            </p>
            {(
              [
                [t("梯度提升树", "Boosted trees"), sample.margin],
                [
                  rules
                    ? t("原规则评分", "Rule score")
                    : t("逻辑回归", "Logistic regression"),
                  baseline,
                ],
              ] as const
            ).map(([name, m]) => (
              <div className="interval" key={name}>
                <span>{name}</span>
                <div className="rail" aria-hidden>
                  <i
                    style={{
                      left: ((m.ci[0] - 0.4) / 0.6) * 100 + "%",
                      width: ((m.ci[1] - m.ci[0]) / 0.6) * 100 + "%",
                    }}
                  />
                  <b style={{ left: ((m.auc - 0.4) / 0.6) * 100 + "%" }} />
                </div>
                <strong>{m.auc.toFixed(4)}</strong>
                <small>{m.ci.map((v) => v.toFixed(3)).join(" – ")}</small>
              </div>
            ))}
            <small>
              {t(
                "圆点表示 AUROC，横线为 2,000 次企业重采样的 95% 区间。虚线为随机排序 0.5。",
                "AUROC with 95% intervals from 2,000 issuer resamples. Dashed line marks chance (0.5).",
              )}
            </small>
          </div>
        </div>
        <aside>
          <b>{t("留出组结果可确认", "Verified holdout outcomes")}</b>
          <strong>
            {test.n} <span>/ {total}</span>
          </strong>
          <div className="labelbar" aria-hidden>
            <i style={{ width: (100 * test.n) / total + "%" }} />
          </div>
          <small>
            {results.labels.test.INSUFFICIENT_DATA}{" "}
            {t("家资料不足", "insufficient")} ·{" "}
            {results.labels.test.REQUIRES_HUMAN_REVIEW}{" "}
            {t("家结果不确定", "ambiguous")}
          </small>
          <p>
            {t(
              "仅对可确认样本计算，可能存在选择偏差。校准样本仅 92 家，未发布概率。E5 前瞻验证尚未完成。",
              "Metrics condition on verified outcomes and may be selection biased. Only 92 calibration labels. Probabilities withheld. Prospective E5 remains pending.",
            )}
          </p>
          <details>
            <summary>
              {t(
                "未确认结果会怎样影响排名？",
                "What if all missing outcomes were known?",
              )}
            </summary>
            <small>
              {t(
                "若把未确认结果按所有可能的好坏组合补全，全部留出企业的 AUROC 范围为 ",
                "Across all binary completions of missing outcomes, full holdout AUROC spans ",
              )}
              {results.post_hoc_binary_completion_auc_bounds
                .map((x) => x.toFixed(4))
                .join(" – ")}
              {t(
                "。这是极端情形范围，并非置信区间。",
                " under extreme assignments. This is a sensitivity range, outside the confidence analysis.",
              )}
            </small>
          </details>
        </aside>
      </div>
    </section>
  );
}

const factors: Record<string, [string, string]> = {
  size: ["资产规模", "Log assets"],
  sales: ["营收 / 资产", "Sales / assets"],
  profit: ["净利润 / 资产", "Net income / assets"],
  cash_flow: ["经营现金流 / 资产", "Operating cash flow / assets"],
  accruals: ["应计利润 / 资产", "Accruals / assets"],
  free_cash: ["自由现金流 / 资产", "Free cash flow / assets"],
  investment: ["资本支出 / 资产", "Capex / assets"],
  margin: ["净利率", "Net margin"],
  operating_margin: ["营业利润率", "Operating margin"],
  equity: ["权益 / 资产", "Equity / assets"],
  current_ratio: ["流动比率", "Current ratio"],
  receivables: ["应收款 / 资产", "Receivables / assets"],
  inventory: ["存货 / 资产", "Inventory / assets"],
  retained: ["留存收益 / 资产", "Retained earnings / assets"],
  sales_growth: ["营收增速", "Sales growth"],
};
const capital: Record<string, [string, string]> = {
  BHCAP793: ["核心一级资本充足率", "CET1"],
  BHCA7206: ["一级资本充足率", "Tier 1"],
  BHCA7205: ["总资本充足率", "Total capital"],
  BHCA7204: ["一级杠杆率", "Tier 1 leverage"],
};

export function AnnualInsights({ r }: { r: AnnualReport }) {
  const { t } = useLanguage();
  const screen = r.assessment.annual_screen;
  const reg = screen?.regulatory,
    forecast = screen?.outlook;
  if (reg)
    return (
      <section className="reg">
        <div className="spotTop">
          <h3>{t("控股公司监管资本", "Holding company capital")} · FR Y-9C</h3>
          <a href={reg.source}>FFIEC　/　RSSD {reg.rssd} ↗</a>
        </div>
        <div className="capital">
          {Object.entries(reg.metrics).map(([code, m]) => {
            const change = m.prior === null ? null : m.value - m.prior;
            return (
              <div key={code}>
                <b>{t(...capital[code])}</b>
                <small>{code}</small>
                <strong>{m.value.toFixed(2)}%</strong>
                <span>
                  {change == null
                    ? t("上期不可比", "No prior")
                    : t("同比 ", "YoY ") +
                      (change > 0 ? "+" : "") +
                      change.toFixed(2) +
                      " pp"}
                </span>
                <div className="track" aria-hidden>
                  <i style={{ left: m.rank * 100 + "%" }} />
                </div>
                <small>
                  P{(m.rank * 100).toFixed(1)} · {t("中位数", "Median")}{" "}
                  {m.median.toFixed(2)}%
                </small>
              </div>
            );
          })}
        </div>
        <small>
          {reg.period} · {Object.values(reg.metrics)[0].n}{" "}
          {t(
            "家其他控股公司。按合并口径匹配，分位只作描述，不能认定监管达标。",
            "other holding companies. Consolidated snapshot only. Regulatory compliance requires separate review.",
          )}
        </small>
      </section>
    );
  if (!forecast)
    return r.inputs.entity_type === "bank" ? (
      <p className="service">
        {t(
          "未找到同时通过主体、期间和资产核对的 FR Y-9C 记录。六项银行核验仅使用年报。",
          "No FR Y-9C match across entity, period and assets. Bank checks use the filing alone.",
        )}
      </p>
    ) : null;
  const drivers = Object.entries(forecast.contributions)
    .filter(([key, v]) => v !== 0 && forecast.features[key] != null)
    .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
    .slice(0, 3);
  return (
    <section className="outlook">
      <div>
        <b>{t("未来 12 个月财务恶化排序", "12-month deterioration rank")}</b>
        <strong>P{forecast.percentile.toFixed(1)}</strong>
        <div className="track" aria-hidden>
          <i style={{ left: forecast.percentile + "%" }} />
        </div>
        <small>
          {forecast.reference_n.toLocaleString("en-US")}{" "}
          {t(
            "条历史训练记录 · 越高越需关注",
            "training observations · Higher ranks warrant attention",
          )}
        </small>
      </div>
      <div>
        <b>{t("影响排序的主要指标", "Leading model contributions")}</b>
        {drivers.map(([key, v]) => (
          <div className="driver" key={key}>
            <span>
              {t(...factors[key.replace(/^change_/, "")])}
              {key.startsWith("change_") ? t("变化", " change") : ""}
            </span>
            <span className="impact" aria-hidden>
              <i
                style={{
                  [v > 0 ? "left" : "right"]: "50%",
                  width: Math.abs(v / drivers[0][1]) * 50 + "%",
                  background: v > 0 ? "#eeaf5b" : "#40d6be",
                }}
              />
            </span>
            <span>
              {v > 0 ? t("↑ 推高", "↑ Raises") : t("↓ 拉低", "↓ Lowers")}
            </span>
          </div>
        ))}
        <small>
          {t("已观测", "Observed")} {forecast.observed}/{forecast.total} ·{" "}
          {t(
            "仅列已观测项。模型贡献不代表因果。",
            "Observed features only. Associations are noncausal.",
          )}
        </small>
      </div>
      <div>
        <b>{t("如何解读", "Interpretation")}</b>
        <p>
          {t(
            "这是历史模型的相对位置，不能读成违约概率。缺项按训练中位数填充。筛查结论独立计算。",
            "Relative rank only. Missing features use training medians. This cannot estimate default probability or change the screen.",
          )}
        </p>
        <a href={study}>{t("查看模型验证", "Model validation")} ↗</a>
      </div>
    </section>
  );
}
