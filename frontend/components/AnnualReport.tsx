"use client";
import { ReactNode, useState } from "react";
import {
  bytes,
  reportName,
  type AnnualReport as Report,
} from "../lib/annual.mjs";
import { useLanguage } from "./Language";
import { AnnualInsights } from "./AnnualInsights";
import { AnnualChecks, PeerRanks } from "./AnnualChecks";
import { Finding, Comparison, label } from "./AnnualEvidence";
const reasons: Record<string, [string, string]> = {
  INSUFFICIENT_VERIFIED_EVIDENCE: [
    "整体判断需要能追溯到年报的规则证据。单项核验独立列出。",
    "An overall decision needs traceable rule evidence. Individual checks are shown separately.",
  ],
  EVIDENCE_FRAGILITY_NOT_ESTIMABLE: [
    "还无法测试移除一项证据对整体判断的影响。",
    "The effect of removing an evidence item could not be estimated.",
  ],
  PROPOSED_DECISION_WITHHELD: [
    "评分引擎没有给出公司层面的结论。",
    "The scoring engine withheld a company-level conclusion.",
  ],
  EVIDENCE_FRAGILITY_HIGH: [
    "少数关键证据的变化可能改变判断。",
    "Small changes to key evidence can change this result.",
  ],
  OUTSIDE_VALIDATED_DISTRIBUTION: [
    "至少一项指标超出行业参考范围。核对口径与同业可比性。",
    "A ratio lies outside the reference range. Check definitions and comparability.",
  ],
  DISTRIBUTION_VALIDITY_UNKNOWN: [
    "尚不能确认参考数据适用于这家公司。",
    "The reference data may not fit this company.",
  ],
  ASSURANCE_POLICY_UNCALIBRATED: [
    "规则尚未校准，不能据此推算违约概率。",
    "The rules are uncalibrated and cannot estimate default probability.",
  ],
};
export type Saved = {
  report: Report;
  files: Record<string, string>;
  sample?: string;
};
function Downloads({ saved }: { saved: Saved }) {
  const { t } = useLanguage();
  function save(k: string) {
    const link = document.createElement("a");
    const mime: Record<string, string> = {
      pdf: "application/pdf",
      csv: "text/csv",
    };
    const ext = k === "certificate" ? "certificate.json" : k;
    const url = saved.sample
      ? "/examples/" + saved.sample + "." + ext
      : URL.createObjectURL(
          new Blob([bytes(saved.files[k])], {
            type: mime[k] || "application/json",
          }),
        );
    link.href = url;
    link.download = reportName(saved.report, k, saved.sample);
    link.click();
    if (!saved.sample) setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  return (
    <div className="downloads">
      <div className="inline">
        <button className="primary" onClick={() => save("pdf")}>
          {t("下载报告 PDF", "Download PDF")}
        </button>
        <button onClick={() => save("csv")}>
          {t("指标 CSV", "Metrics CSV")}
        </button>
      </div>
      <details>
        <summary>{t("技术文件", "Technical files")}</summary>
        <div className="inline">
          <button onClick={() => save("json")}>
            {t("分析 JSON", "Analysis JSON")}
          </button>
          <button onClick={() => save("certificate")}>
            {t("证书 JSON", "Certificate JSON")}
          </button>
        </div>
        <small>{saved.report.id}</small>
      </details>
      {!saved.sample && (
        <small>
          {t(
            "实时报告仅保留在本页，请在离开前下载。",
            "Save before leaving this page. Live reports stay in this tab.",
          )}
        </small>
      )}
    </div>
  );
}

function ReviewActions({ report }: { report: Report }) {
  const { t, zh } = useLanguage();
  const plan = report.assessment.review_plan;
  if (!plan) return null;
  const message = {
    COMPLETE: t("本轮无需补证", "No additional evidence requested"),
    CONFLICT: t("先核对冲突金额", "Resolve conflicting amounts first"),
    RISK: t("优先核对高风险信号", "Review elevated signals first"),
    EVIDENCE: t("核对原始申报，补齐证据", "Confirm missing filing evidence"),
    POLICY: plan.reference === "BANK"
      ? t("银行专项核验仍需行业复核", "Bank-specific checks require sector review")
      : t("核对授权条件和适用范围", "Review authorization and scope"),
  }[plan.route];
  return <div className="reviewActions">
    <b>{message}</b>
    {[...plan.conflicts, ...plan.high_priority].length > 0 &&
      <small>{[...plan.conflicts, ...plan.high_priority].join(" · ")}</small>}
    {plan.acquisition.map(a => <small key={a.field}>
      SEC · {a.concept} · {a.method === "sec-cash-statement/v1" &&
        <>{t("现金流量表", "Cash-flow statement")}{a.label && ` · ${a.label}`} · </>}{a.status === "VERIFIED" ? t("已与原文核对", "Corroborated")
        : a.status === "MISMATCH" ? t("来源冲突", "Mismatch") : t("未能补齐", "Unavailable")}
    </small>)}
    {plan.acquisition.some(a => a.policy) && <details>
      <summary>{t("补证请求如何排序？", "How were requests prioritized?")}</summary>
      <p>{t("先看能解决的检查项，再参考同类请求的核验率、决策影响和耗时。样本不足 4 次的字段采用初始估计。", "Coverage comes first. Ties use historical verification, decision impact and latency. Fields with fewer than four attempts use the prior.")}</p>
      {Object.entries(plan.acquisition.find(a => a.policy)?.policy?.estimates ?? {}).map(([key, e]) =>
        <small key={key}>{label(key, zh)} · {e.n
          ? t(`核验 ${e.verified}/${e.n} · 改变待定决策 ${e.improved} 次 · 平均 ${Math.round(e.cost_ms / e.n)} 毫秒（单次上限 5 秒）`,
              `${e.verified}/${e.n} verified · ${e.improved} decisions resolved · mean ${Math.round(e.cost_ms / e.n)} ms (capped at 5 s each)`)
          : t("初始估计", "Prior")}</small>)}
    </details>}
    {plan.tasks.length > 0 && <ol>{plan.tasks.map(a =>
      <li key={a.field}>{label(a.field, zh)} · {a.checks.join(" / ")}</li>)}</ol>}
  </div>;
}

function JointTrials({ report }: { report: Report }) {
  const { t, zh } = useLanguage();
  const single = report.assessment.final_sensitivity;
  const pairs = single?.pairs;
  const [filter, choose] = useState<"all" | "joint">("joint");
  if (!single || !pairs || (!pairs.completed && !pairs.not_evaluated)) return null;
  const names = new Map(single.trials.map(r => [r.evidence_id,
    r.inputs.map(i => label(i, zh)).join(" / ") + " · " + r.periods.join(", ")]));
  const joint = !!pairs.joint_only && filter === "joint";
  return <details className="decisionTrials jointTrials">
    <summary>{t("双项失效才改变结论", "Changes unique to paired loss")} · {pairs.joint_only ?? "—"} / {pairs.completed}</summary>
    <p>{t("每次同时降低两项来源的核验等级。在完成的组合中，最终结论改变", "Downgrade two sources together. Changed decisions across completed pairs")} {pairs.changes ?? "—"} / {pairs.completed} · {t("未评估", "Not evaluated")} {pairs.not_evaluated}</p>
    <p>{t("下方优先显示单独降低任一项均不改变结论的组合。未评估的组合不能视作稳定。", "Joint-only changes require both single trials to leave the decision unchanged. Untested pairs remain unknown.")}</p>
    {!!pairs.joint_only && <button type="button" onClick={() => choose(joint ? "all" : "joint")}>
      {joint ? t("查看全部已尝试组合", "Show all attempted pairs") : t("只看联合影响", "Show joint-only changes")}
    </button>}
    <ul>{pairs.trials.filter(r => !joint || r.joint_only).map(row =>
      <li key={row.evidence_ids.join(":")}>
        <span>{row.evidence_ids.map(id => names.get(id)).join("  +  ")}</span>
        <b>{row.final_decision ? single.baseline + " → " + row.final_decision : t("未完成", "Incomplete")}</b>
      </li>)}</ul>
  </details>;
}

function DecisionTrials({ report }: { report: Report }) {
  const { t, zh } = useLanguage();
  const result = report.assessment.final_sensitivity;
  if (!result) return null;
  if (!result.completed)
    return <p>{t("暂无可用的最终结论复算结果。", "No completed final decision trials.")}</p>;
  const causes: Record<string, string> = {
    evidence: t("缺少已核验证据", "Evidence missing"),
    fragility: t("初判对证据敏感", "Fragile proposal"),
    fragility_unknown: t("无法评估稳定性", "Stability unknown"),
    distribution: t("超出参考范围", "Outside reference"),
    distribution_unknown: t("缺少适用参考", "Reference unavailable"),
    distribution_warning: t("披露覆盖异常", "Reporting anomaly"),
    runtime_failure: t("分析环节未完成", "Incomplete analysis"),
    disagreement: t("分歧过大", "High disagreement"),
  };
  return (
    <details className="decisionTrials">
      <summary>
        {t("重新核验后，最终结论改变", "Final decision changed in")}{" "}
        {result.changes} / {result.completed} {t("次", "trials")}
      </summary>
      <p>{t(
        "每次保留金额，将一项已核验来源改为仅定位，再重跑年报准入和授权。共用同一来源的项目同时变化。此处显示证据依赖，不能推算误判率。",
        "Each trial keeps amounts fixed and marks one shared source as located only, then reruns screening and authorization. This measures dependence on evidence, not an error rate.",
      )}</p>
      {result.not_evaluated > 0 && <p>{t("未完成", "Not evaluated")} · {result.not_evaluated}</p>}
      <ul>
        {result.trials.map((row) => (
          <li key={row.evidence_id}>
            <span>{row.inputs.map((key) => label(key, zh)).join(" · ")}</span>
            <b>{row.final_decision ? result.baseline + " → " + row.final_decision : t("未完成", "Incomplete")}</b>
            <small>
              {row.periods.join(" / ")}
              {row.proposed_decision && " · " + t("初判 ", "Proposal ") + row.proposed_decision}
              {row.admitted === false && t(" · 未满足年报准入条件", " · Annual admission withheld")}
              {row.blockers?.map((key) => " · " + (causes[key] ?? key))}
            </small>
          </li>
        ))}
      </ul>
    </details>
  );
}

export function AnnualReport({
  saved,
  children,
  period,
  recent,
}: {
  saved: Saved;
  children?: ReactNode;
  recent?: ReactNode;
  period?: ReactNode;
}) {
  const { t, zh } = useLanguage();
  const r = saved.report,
    { assessment: a, filing: f, brief: b, management: m } = r;
  const paid = f.model !== "disabled",
    failed = paid && f.narrative !== "excerpts reviewed";
  const bank = r.inputs.entity_type === "bank";
  const metrics = Object.entries(a.metrics).filter(
    ([k]) => !bank || k.startsWith("bank_"),
  );
  const stability = a.assurance.evidence_fragility;
  const missing = metrics.filter(([, v]) => v.value == null);
  const outcome: Record<string, string> = {
    REVIEW: t("需人工复核", "Human review needed"),
    ABSTAIN: t("证据不足，暂不判断", "Insufficient evidence"),
    PASS: t("年报规则筛查通过", "Annual screen passed"),
  };
  return (
    <article className="review">
      <div className="reportHead">
        <div>
          <small>
            {saved.sample
              ? t("存档样例", "Archived sample")
              : t("公开年报", "Public filing")}{" "}
            · {f.form} · {t("截至", "Ended")} {f.period}
          </small>
          <h2 tabIndex={-1} id="result-title">
            {a.company}
          </h2>
        </div>
        {period}
      </div>
      <nav className="jump" aria-label={t("报告导航", "Report sections")}>
        <a className="verdict" data-result={a.final_decision} href="#decision">
          {a.final_decision}　{outcome[a.final_decision] || ""} ↓
        </a>
        <a href="#checks">{t("六项核验", "Checks")}</a>
        <a href="#evidence">{t("原始证据", "Evidence")}</a>
        <a href="#exports">{t("下载报告", "Downloads")} ↓</a>
      </nav>
      <AnnualInsights r={r} />
      <AnnualChecks r={r} />
      <div className="reportGrid">
        <div>
          <section
            id="decision"
            className="decision"
            data-result={a.final_decision}
          >
            <strong>
              {t("筛查结论", "Screening result")} ·{" "}
              {outcome[a.final_decision] || a.final_decision}
            </strong>
            <small>
              {a.final_decision} · {t("可用指标", "Core indicators")}{" "}
              {m.coverage}/{m.total} ·{" "}
              {paid
                ? failed
                  ? t("披露解读未完成", "Disclosure review incomplete")
                  : t("已检查披露片段", "Excerpts reviewed")
                : t("未调用披露解读服务", "No AI review")}
            </small>
            {a.annual_screen && (
              <p>
                {a.final_decision === "PASS"
                  ? t(
                      `全部规则中有 ${a.triggered_rules.length} 条触发。仅适用于本期年报，未授权自动授信。`,
                      `${a.triggered_rules.length} rule alerts retained. This filing only. No automatic credit approval.`,
                    )
                  : a.annual_screen.peers.reason === "DATE"
                    ? t(
                        "申报日期超出参考期，请核对同年行业数据。",
                        "Filing outside the reference period. Check contemporaneous peers.",
                      )
                    : a.annual_screen.peers.reason === "SMALL_GROUP"
                      ? t(
                          "至少一项可比样本不足 80 家。需补充同业资料。",
                          "Fewer than 80 peers for a ratio. Additional industry data needed.",
                        )
                      : !bank && b.checks?.some((q) => q.status === "open")
                        ? t(
                            "待补证项会影响部分核验，已触发的风险提示仍然有效。",
                            "Open checks do not cancel existing risk alerts.",
                          )
                        : a.assurance.reason_codes.includes(
                              "OUTSIDE_VALIDATED_DISTRIBUTION",
                            )
                          ? t(...reasons.OUTSIDE_VALIDATED_DISTRIBUTION)
                          : !bank && !a.annual_screen.admitted
                            ? t(
                                "核对评分规则、数据冲突及证据完整性。六项核验无法单独解除复核。",
                                "Check additional rules, conflicting facts and source coverage.",
                              )
                            : null}
              </p>
            )}
            {stability && stability.ablations.length > 0 && (
              <p>
                {t("逐条移除原始证据", "Single-source removals")} ·{" "}
                {stability.ablations.length} {t("次", "trials")} ·{" "}
                {stability.decision_flip_count}{" "}
                {t("次改变初判", "proposal flips")}
                {stability.largest_single_evidence_impact != null &&
                  ` · ${t("最大分差", "Max change")} ${stability.largest_single_evidence_impact}`}
              </p>
            )}
            <ReviewActions report={r} />
            <DecisionTrials report={r} />
            <JointTrials report={r} />
            {failed && (
              <p role="alert">
                {t(
                  "财务结果可用。解读未完成，再次提交前请核对用量。",
                  "Financial results are available. Check usage before retrying.",
                )}{" "}
                ({f.narrative})
              </p>
            )}
            {b.notes.map((n, i) => (
              <p key={i}>{t(...n)}</p>
            ))}
            <details>
              <summary>
                {t("查看判断依据与局限", "Decision and limitations")}
              </summary>
              {a.assurance.reason_codes.map((code) => (
                <p key={code}>{reasons[code] ? t(...reasons[code]) : code}</p>
              ))}
              <p>
                {t("与年报原文匹配的金额", "Amounts matched to the filing")}{" "}
                {f.facts.filter((x) => x.context).length}/{f.facts.length} ·{" "}
                {t(
                  "筛查结果不能用作违约概率。",
                  "Screening results are not default probabilities.",
                )}
              </p>
              {f.reconciled?.map((x) => (
                <p key={x.item + x.period}>
                  {t("按披露精度核对", "Reconciled at reported precision")} ·{" "}
                  {x.period} · {label(x.item, zh)} ·{" "}
                  {x.observations
                    .map(([n]) => n.toLocaleString("en-US"))
                    .join(" / ")}{" "}
                  → {x.amount.toLocaleString("en-US")}
                </p>
              ))}
              {f.conflicting_facts.length > 0 && (
                <p>
                  {t("冲突项", "Conflicts")} · {f.conflicting_facts.join(", ")}
                </p>
              )}
              {f.changed_comparatives.length > 0 && (
                <p>
                  {t("修订项", "Revisions")} ·{" "}
                  {f.changed_comparatives.join(", ")}
                </p>
              )}
              {missing.map(([k, v]) => (
                <small key={k}>
                  {label(k, zh)} · {v.missing_reason}
                </small>
              ))}
            </details>
          </section>
          {b.priorities.length > 0 && (
            <h3>{t("优先核对", "Review priorities")}</h3>
          )}
          {b.priorities.map((q) => (
            <Finding key={q.id} r={r} q={q} />
          ))}
          {b.others.length > 0 && (
            <details className="others">
              <summary>
                {t("其他提示", "Other findings")} ({b.others.length})
              </summary>
              {b.others.map((q) => (
                <Finding key={q.id} r={r} q={q} />
              ))}
            </details>
          )}
        </div>
        <aside>
          {b.changes.length > 0 && (
            <div className="changes">
              <strong>{t("与上期相比", "Year over year")}</strong>
              {b.changes.map((c) => (
                <p key={c[0]}>{t(...c)}</p>
              ))}
            </div>
          )}
          <PeerRanks r={r} />
          <div id="exports">
            <Downloads saved={saved} />
          </div>
          <div className="filingLink">
            <a href={f.url} target="_blank" rel="noreferrer">
              {t("打开 SEC 年报原文", "Open SEC filing")} ↗
            </a>
            <small>
              {f.accession} · CIK {f.cik}
            </small>
            {f.amendments.map((x) => (
              <a key={x.url} href={x.url} target="_blank" rel="noreferrer">
                {t("查看修订", "Amendment")} {x.filed} ↗
              </a>
            ))}
          </div>
          {children}
        </aside>
      </div>
      {recent}
      <div id="evidence">
        <Comparison r={r} />
      </div>
      <details className="appendix" open={paid && !failed}>
        <summary>
          {t("披露原文与解读", "Filing excerpts and disclosure review")}
        </summary>
        <p>
          {paid
            ? f.model +
              " · " +
              f.narrative +
              " · " +
              f.requests +
              t(" 次请求", " request(s)")
            : t(
                "只展示原文片段，未启用 AI。",
                "Filing excerpts only. No AI review.",
              )}
        </p>
        {r.disclosures.map((d, i) => (
          <blockquote key={i}>
            <strong>{d.claim}</strong>
            <p>
              “{d.evidence.source_text}” · {d.evidence.page}
            </p>
          </blockquote>
        ))}
        {!r.excerpts.length && (
          <p>
            {t(
              "未取得可用片段，请直接核对年报。",
              "No excerpts available. Check the filing.",
            )}
          </p>
        )}
        {r.excerpts.map((q) => (
          <details key={q.topic}>
            <summary>
              {q.topic} · {t("文本块", "Block")} {q.page}
            </summary>
            <blockquote>{q.text}</blockquote>
          </details>
        ))}
      </details>
      <details className="appendix">
        <summary>
          {t("技术附录与核验记录", "Technical appendix and audit record")}
        </summary>
        <p>
          {a.proposed_decision} → {a.final_decision} ·{" "}
          {a.assurance.assurance_status}
        </p>
        <small>
          {r.certificate.policy_version} · {r.certificate.certificate_hash}
        </small>
        {!bank &&
          a.models.map((x) => (
            <p key={x.name}>
              {x.name} · {x.output ?? "—"} · {x.interpretation} ·{" "}
              {x.applicability}
            </p>
          ))}
        {metrics.map(([k, v]) => (
          <p key={k}>
            <b>{k}</b> · {v.value ?? v.missing_reason}
            <br />
            {v.formula}
          </p>
        ))}
      </details>
    </article>
  );
}
