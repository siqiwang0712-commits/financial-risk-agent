"use client";
import { ReactNode } from "react";
import {
  bytes,
  reportName,
  type AnnualReport as Report,
} from "../lib/annual.mjs";
import { useLanguage } from "./Language";
import { AnnualChecks } from "./AnnualChecks";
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
  const missing = Object.entries(a.metrics).filter(([, v]) => v.value == null);
  const outcome: Record<string, string> = {
    REVIEW: t("需人工复核", "Human review needed"),
    ABSTAIN: t("证据不足，暂不判断", "Insufficient evidence"),
    PASS: t("通过当前检查", "Passed current checks"),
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
      <AnnualChecks r={r} />
      <div className="reportGrid">
        <div>
          <section className="decision">
            <strong>
              {t("整体判断", "Overall decision")} ·{" "}
              {outcome[a.final_decision] || a.final_decision}
            </strong>
            <small>
              {a.final_decision} · {t("可用指标", "Core indicators")}{" "}
              {m.coverage}/{m.total} ·{" "}
              {paid
                ? failed
                  ? t("披露解读未完成", "Disclosure review incomplete")
                  : t("已检查披露片段", "Excerpts reviewed")
                : t("未调用模型", "No AI review")}
            </small>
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
          <Downloads saved={saved} />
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
      <Comparison r={r} />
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
        {a.models.map((x) => (
          <p key={x.name}>
            {x.name} · {x.output ?? "—"} · {x.interpretation} ·{" "}
            {x.applicability}
          </p>
        ))}
        {Object.entries(a.metrics).map(([k, v]) => (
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
