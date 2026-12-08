"use client";
import Link from "next/link";
import { useEffect, useState, useRef, FormEvent } from "react";
import { Guardian } from "./Guardian";
import { bytes, readAnnual } from "../lib/annual.mjs";
import { release } from "../lib/project";
import { account } from "../lib/account";
import "./online.css";
const examples: Record<string, string> = {
  apple: "Apple",
  microsoft: "Microsoft",
  alphabet: "Alphabet",
  amazon: "Amazon",
  nvidia: "NVIDIA",
  walmart: "Walmart",
  "home-depot": "Home Depot",
  ford: "Ford",
  exxon: "Exxon Mobil",
  jpmorgan: "JPMorgan Chase",
  metlife: "MetLife",
  "american-airlines": "American Airlines",
  spirit: "Spirit Airlines · 2024",
};

type Files = Record<string, string>;
type Report = {
  assessment_status: string;
  executive_summary: string;
  assessment_confidence?: {
    stability: string;
    as_of: string;
    critical_gaps: string[];
  };
  risk_assessment: {
    rating: string;
    score: number | null;
    sensitivity_range: number[];
    outlook: string;
    scope: string;
  };
  risk_dimensions: {
    name: string;
    rating: string;
    score: number | null;
    trend: string;
    executed: number;
    applicable: number;
    drivers: string[];
    unresolved: string[];
  }[];
  industry_analysis: {
    financial?: boolean;
    sector_metrics?: Record<string, number | null>;
    research?: { stop: string; spent: number; candidates: number };
    name: string;
    focus: string;
    benchmark: string;
  };
  historical_performance: {
    period: string;
    url: string;
    figures: Record<string, number | null>;
  }[];
  scenario_analysis: {
    name: string;
    formula: string;
    interpretation?: string;
    usd: number;
  }[];
  recommended_actions: string[];
  key_risk_drivers: string[];
  mitigating_factors: string[];
  assurance: { authorization: string };
  checks: {
    id: string;
    status: string;
    observed: Record<string, unknown>;
    interpretation: string;
    conditions: unknown[];
    sources: unknown;
  }[];
  evidence: { coverage: Record<string, number | null> };
  investigation: unknown[];

  id: string;
  filing: {
    updates?: {
      form: string;
      filed: string;
      url: string;
      items: string[];
      unavailable?: boolean;
    }[];
    statement_url?: string;
    url: string;
    period: string;
    previous: { period: string } | null;
    form: string;
    accession: string;
    cik: string;
    model: string;
    narrative: string;
    requests: number;
    reported_tokens: number | null;
    facts: {
      concept: string;
      amount: number;
      unit: string;
      end: string;
      context: string | null;
      url: string;
    }[];
    conflicting_facts: string[];
    amendments: { url: string; filed: string }[];
    changed_comparatives: string[];
    derivations: string[];
  };
  assessment: {
    company: string;
    proposed_decision: string;
    final_decision: string;
    assurance: { assurance_status: string; reason_codes: string[] };
    triggered_rules: {
      rule_id: string;
      severity: string;
      rationale: string;
      evidence: string[];
    }[];
    models: {
      name: string;
      output: number | null;
      interpretation: string;
      applicability: string;
    }[];
    metrics: Record<
      string,
      { value: number | null; formula: string; missing_reason: string }
    >;
  };
  certificate: {
    created_at: string;
    policy_version: string;
    certificate_hash: string;
    agent_trace: unknown;
  };
  management: { coverage: number; total: number; findings: string[] };
  overview: string[][];
  disclosures: {
    claim: string;
    evidence: { page: number; source_text: string };
  }[];
  excerpts: { topic: string; page: number; text: string }[];
};
const names = {
  pdf: "PDF report",
  csv: "Metrics CSV",
  json: "Analysis JSON",
  certificate: "Certificate JSON",
};
function Result({
  r,
  files,
  example,
}: {
  r: Report;
  files: Files;
  example?: string;
}) {
  const { assessment: a, filing: f, management: m, certificate: c } = r;
  function save(k: string) {
    const link = document.createElement("a");
    const url = !example
      ? URL.createObjectURL(
          new Blob([bytes(files[k])], {
            type:
              k === "pdf"
                ? "application/pdf"
                : k === "csv"
                  ? "text/csv"
                  : "application/json",
          }),
        )
      : "/examples/" +
        example +
        "." +
        (k === "certificate" ? "certificate.json" : k);
    link.href = url;
    link.download = r.id + "." + (k === "certificate" ? "certificate.json" : k);
    link.click();
    if (!example) setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  return (
    <article className="review">
      <div className="eyebrow">
        Annual review · {f.form} · {f.period}
      </div>
      <h2>{a.company}</h2>
      <p>
        <a href={f.url}>SEC filing {f.accession}</a> · CIK {f.cik} · Reviewed{" "}
        {c.created_at.slice(0, 10)}
      </p>
      <div className="downloads">
        {Object.entries(names).map(([k, v]) => (
          <button
            type="button"
            key={k}
            disabled={!example && !files[k]}
            onClick={() => save(k)}
          >
            {v}
          </button>
        ))}
      </div>
      <div className="brief">
        <div>
          <h3>Executive summary</h3>
          <p>{r.executive_summary}</p>
          {!r.industry_analysis.financial && <p>{m.findings.join(" ")}</p>}
          {r.assessment_confidence?.critical_gaps.length ? (
            <p className="fine">
              The rating could change with evidence about{" "}
              {r.assessment_confidence.critical_gaps
                .map((v) => v.replaceAll("_", " "))
                .join(", ")}
              .
            </p>
          ) : null}
        </div>
        <aside>
          <b>
            {r.risk_assessment.rating.replaceAll("_", " ")}{" "}
            {r.risk_assessment.score === null
              ? ""
              : r.risk_assessment.score + "/100"}
          </b>
          <p>
            {r.assessment_confidence?.stability ?? r.assessment_status} ·
            Outlook {r.risk_assessment.outlook}
          </p>
          <p>Sensitivity {r.risk_assessment.sensitivity_range.join("–")}</p>
          <small>{r.risk_assessment.scope}</small>
          <p>
            {m.coverage} of {m.total} core indicators available
            <br />
            {f.facts.filter((x) => x.context).length} of {f.facts.length}{" "}
            amounts matched to Inline XBRL
          </p>
        </aside>
      </div>
      <h3>Risk drivers and mitigating factors</h3>
      {!r.key_risk_drivers.length && !r.mitigating_factors.length && (
        <p>No supported drivers in the completed checks.</p>
      )}
      {[...r.key_risk_drivers.slice(0, 5), ...r.mitigating_factors].map((t) => (
        <p className="finding" key={t}>
          {t}
        </p>
      ))}
      <h3>Recommended actions</h3>
      <ol>
        {r.recommended_actions.map((t) => (
          <li key={t}>{t}</li>
        ))}
      </ol>
      <h3>Recent evidence</h3>
      <p>
        As of {r.assessment_confidence?.as_of ?? f.period} · Annual figures
        remain on their original reporting basis.
      </p>
      {f.statement_url && f.statement_url !== f.url && (
        <p>
          <a href={f.statement_url}>Audited statements in EX-13</a>
        </p>
      )}
      {f.updates?.map((v) => (
        <p key={v.url}>
          <a href={v.url}>
            {v.form} filed {v.filed}
          </a>{" "}
          {v.items.length
            ? " · Items " + v.items.join(", ")
            : v.unavailable
              ? " · Document unavailable"
              : ""}
        </p>
      ))}
      {r.industry_analysis.sector_metrics && (
        <>
          <h3>{r.industry_analysis.name} indicators</h3>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Indicator</th>
                  <th>Ratio or annual change</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(r.industry_analysis.sector_metrics).map(
                  ([k, v]) => (
                    <tr key={k}>
                      <td>{k.replaceAll("_", " ")}</td>
                      <td>{v == null ? "—" : (v * 100).toFixed(2) + "%"}</td>
                    </tr>
                  ),
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
      <h3>Financial overview</h3>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Indicator</th>
              <th>{f.period}</th>
              <th>{f.previous?.period ?? "Previous"}</th>
              <th>Change</th>
            </tr>
          </thead>
          <tbody>
            {r.overview.map((row) => (
              <tr key={row[0]}>
                {row.map((v, i) => (
                  <td key={i}>{v}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="fine">
        USD m denotes millions. Margin changes are in percentage points. A dash
        marks unavailable or non-comparable data. Turnover days use average
        balances.
      </p>
      <h3>Risk dimensions</h3>
      <p>
        {r.industry_analysis.name} · Review {r.industry_analysis.focus}.{" "}
        {r.industry_analysis.benchmark}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Dimension</th>
              <th>Observed risk</th>
              <th>Score</th>
              <th>Checked</th>
              <th>Trend</th>
            </tr>
          </thead>
          <tbody>
            {r.risk_dimensions.map((d) => (
              <tr key={d.name}>
                <td>{d.name.replaceAll("_", " ")}</td>
                <td>{d.rating}</td>
                <td>{d.score ?? "—"}</td>
                <td>
                  {d.executed} / {d.applicable}
                </td>
                <td>{d.trend}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Historical performance</h3>
      <p>USD millions · open the period to inspect the source.</p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Period</th>
              <th>Revenue</th>
              <th>Net income</th>
              <th>Operating cash</th>
              <th>Assets</th>
              <th>Liabilities</th>
            </tr>
          </thead>
          <tbody>
            {r.historical_performance.map((v) => (
              <tr key={v.period}>
                <td>
                  <a href={v.url}>{v.period}</a>
                </td>
                {[
                  "revenue",
                  "net_income",
                  "operating_cash_flow",
                  "total_assets",
                  "total_liabilities",
                ].map((k) => (
                  <td key={k}>
                    {v.figures[k] == null
                      ? "—"
                      : (v.figures[k]! / 1e6).toLocaleString("en-US", {
                          maximumFractionDigits: 1,
                        })}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Illustrative scenarios</h3>
      {r.scenario_analysis.length ? (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Scenario</th>
                <th>Assumption</th>
                <th>Result · USD m</th>
              </tr>
            </thead>
            <tbody>
              {r.scenario_analysis.map((v) => (
                <tr key={v.name}>
                  <td>{v.name}</td>
                  <td>
                    {v.formula}
                    {v.interpretation && (
                      <>
                        <br />
                        <small>{v.interpretation}</small>
                      </>
                    )}
                  </td>
                  <td>
                    {(v.usd / 1e6).toLocaleString("en-US", {
                      maximumFractionDigits: 2,
                    })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>No sector-appropriate scenarios with the available inputs.</p>
      )}
      <h3>Financial screens</h3>
      {a.models.map((x) => (
        <p key={x.name}>
          <b>
            {x.name} {x.output ?? "—"}
          </b>{" "}
          · {x.interpretation}
          <br />
          <small>{x.applicability}</small>
        </p>
      ))}
      <h3>Disclosure review</h3>
      <p>
        {f.model === "disabled"
          ? "Saved filing excerpts. No model review was run."
          : f.model +
            " · " +
            f.narrative +
            " · " +
            f.requests +
            " request(s) · " +
            (f.reported_tokens ?? "unreported") +
            " tokens"}
      </p>
      {f.model !== "disabled" && f.narrative !== "excerpts reviewed" && (
        <p role="alert">
          Financial calculations are available. Check the provider account and
          filing text before starting another review.
        </p>
      )}
      {r.disclosures.map((d, i) => (
        <blockquote key={i}>
          <b>{d.claim}</b>
          <p>
            “{d.evidence.source_text}” · Block {d.evidence.page}
          </p>
        </blockquote>
      ))}
      <p className="fine">
        Source blocks refer to 6,000-character sections of the cleaned filing.
      </p>
      {r.excerpts.map((q) => (
        <details key={q.topic}>
          <summary>
            {q.topic} · block {q.page}
          </summary>
          <blockquote>{q.text}</blockquote>
        </details>
      ))}
      <h3>Evidence and workflow authorization</h3>
      <p>{r.assurance.authorization.replaceAll("_", " ")}</p>
      <details>
        <summary>Check ledger · {r.checks.length} checks</summary>
        {Object.entries(r.evidence.coverage).map(([k, v]) => (
          <p key={k}>
            {k.replaceAll("_", " ")} ·{" "}
            {v == null ? "—" : (v * 100).toFixed(1) + "%"}
          </p>
        ))}
        {r.checks.map((c) => (
          <details key={c.id}>
            <summary>
              {c.id} · {c.status}
            </summary>
            <p>{c.interpretation}</p>
            <pre>{JSON.stringify(c, null, 2)}</pre>
          </details>
        ))}
      </details>
      <details>
        <summary>Investigation priorities and source blocks</summary>
        {r.industry_analysis.research && (
          <p>
            {r.industry_analysis.research.spent} of{" "}
            {r.industry_analysis.research.candidates} candidate checks reviewed
            · {r.industry_analysis.research.stop}
          </p>
        )}
        <pre>{JSON.stringify(r.investigation, null, 2)}</pre>
      </details>
      <details>
        <summary>Workflow authorization and assurance</summary>
        <p>
          Proposed {a.proposed_decision} · {a.assurance.assurance_status}
        </p>
        <p>
          {a.assurance.reason_codes
            .map((v) => v.toLowerCase().replaceAll("_", " "))
            .join(" · ")}
        </p>
      </details>
      {f.amendments.map((x) => (
        <p key={x.url}>
          <a href={x.url}>Check amendment filed {x.filed}</a>
        </p>
      ))}
      {f.conflicting_facts.length > 0 && (
        <p>Conflicting amounts excluded · {f.conflicting_facts.join(", ")}</p>
      )}
      {f.changed_comparatives.length > 0 && (
        <p>Revised comparative figures · {f.changed_comparatives.join(", ")}</p>
      )}
      <details>
        <summary>
          Technical appendix · formulas, sources and certificate
        </summary>
        <p>
          {c.policy_version} · {c.certificate_hash}
        </p>
        {Object.entries(a.metrics).map(([key, v]) => (
          <p key={key}>
            <b>{key}</b> · {v.value ?? v.missing_reason}
            <br />
            {v.formula}
          </p>
        ))}
        {f.derivations.map((x) => (
          <p key={x}>{x}</p>
        ))}
        <div className="scroll">
          <table>
            <tbody>
              {f.facts.map((v, i) => (
                <tr key={i}>
                  <td>
                    <a href={v.url}>{v.concept}</a>
                  </td>
                  <td>{v.end}</td>
                  <td>{v.context ?? "Unmatched"}</td>
                  <td>
                    {v.amount.toLocaleString("en-US")} {v.unit}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <details>
          <summary>Agent trace</summary>
          <pre>{JSON.stringify(c.agent_trace, null, 2)}</pre>
        </details>
      </details>
    </article>
  );
}
export function Online({
  sample = false,
  savedId,
}: {
  sample?: boolean;
  savedId?: string;
}) {
  const [ready, setReady] = useState(false),
    [example, setExample] = useState("apple"),
    [r, setR] = useState<Report>(),
    [files, setFiles] = useState<Files>({}),
    [provider, setProvider] = useState("openai"),
    [status, setStatus] = useState(""),
    [error, setError] = useState(""),
    [keep, setKeep] = useState(false);
  const active = useRef<AbortController | null>(null),
    key = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const ctl = new AbortController();
    setError("");
    setReady(false);
    setR(undefined);
    if (savedId) {
      account("get", { id: savedId })
        .then((data) => {
          if (ctl.signal.aborted || !data.files) return;
          setFiles(data.files);
          setR(JSON.parse(new TextDecoder().decode(bytes(data.files.json))));
        })
        .catch(() =>
          setError(
            "Could not open this report. Check your account and history.",
          ),
        );
      return () => ctl.abort();
    }
    fetch(sample ? "/examples/" + example + ".json" : "/api/online", {
      signal: ctl.signal,
      cache: "no-store",
      redirect: "error",
    })
      .then((res) => {
        if (!res.ok) throw new Error("Unavailable");
        return res.json();
      })
      .then((data) => {
        if (ctl.signal.aborted) return;
        if (sample) setR(data);
        else if (
          data.ready &&
          "v" + data.version === release &&
          (location.protocol === "https:" || location.hostname === "127.0.0.1")
        )
          setReady(true);
        else setError("Live review is unavailable. Read a saved report below.");
      })
      .catch(() => {
        if (!ctl.signal.aborted)
          setError("Could not reach the review service. Reload to retry.");
      });
    return () => {
      ctl.abort();
      active.current?.abort();
    };
  }, [sample, example, savedId]);
  useEffect(() => {
    const clear = () => {
      if (key.current) key.current.value = "";
      active.current?.abort();
    };
    window.addEventListener("pagehide", clear);
    return () => window.removeEventListener("pagehide", clear);
  }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!ready || active.current || !key.current) return;
    const form = new FormData(e.currentTarget),
      ctl = new AbortController();
    active.current = ctl;
    setStatus("Connecting to FinRisk");
    setError("");
    setFiles({});
    setR(undefined);
    try {
      const body = JSON.stringify({
        company: form.get("company"),
        year: Number(form.get("year")) || null,
        provider,
        key: key.current.value.trim(),
      });
      if (!keep) key.current.value = "";
      const res = await fetch("/api/online", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": crypto.randomUUID(),
        },
        credentials: "same-origin",
        redirect: "error",
        cache: "no-store",
        signal: ctl.signal,
        body,
      });
      if (!res.ok) {
        setError((await res.json()).error || "Request failed.");
        return;
      }
      const result = await readAnnual<Report>(res.body, setStatus);
      ctl.signal.throwIfAborted();
      if ("error" in result) setError(result.error);
      else {
        if (result.saved === false)
          setError(
            "The archive is unavailable. Download this report before leaving.",
          );
        else if (!result.files.pdf)
          setError(
            "PDF rendering failed. All other downloads remain available.",
          );
        setFiles(result.files);
        setR(result.report);
      }
    } catch {
      setError(
        ctl.signal.aborted
          ? "Stopped. A request already sent to the provider may still be billed."
          : "Connection interrupted. Check provider usage before retrying.",
      );
    } finally {
      setStatus("");
      active.current = null;
    }
  }
  return (
    <div className="wrap online">
      <div className="eyebrow">
        <Guardian size={32} /> FinRisk · Public filings
      </div>
      <h1>
        {sample
          ? "Company reports"
          : savedId
            ? "Saved assessment"
            : "Analyze a company"}
      </h1>
      {sample ? (
        <div className="downloads">
          {Object.entries(examples).map(([slug, label]) => (
            <button
              key={slug}
              aria-pressed={example === slug}
              onClick={() => {
                setR(undefined);
                setExample(slug);
              }}
              disabled={example === slug}
            >
              {label}
            </button>
          ))}
          <Link href="/certificates">Insufficient evidence</Link>
          <Link href="/analyze">Run a new analysis →</Link>
        </div>
      ) : savedId ? null : (
        <div className="entry">
          <form autoComplete="off" onSubmit={submit}>
            <fieldset disabled={!ready || !!status}>
              <label>
                Model provider
                <select
                  value={provider}
                  onChange={(e) => {
                    if (key.current) key.current.value = "";
                    setKeep(false);
                    setProvider(e.target.value);
                  }}
                >
                  <option value="openai">OpenAI</option>
                  <option value="deepseek">DeepSeek</option>
                </select>
              </label>
              <label>
                {provider === "openai" ? "OpenAI" : "DeepSeek"} API Key
                <input
                  ref={key}
                  type="password"
                  autoComplete="off"
                  required
                  maxLength={303}
                  placeholder="Enter your API key"
                />
              </label>
              <small>
                FinRisk forwards your key to the selected provider for one
                billable review. It isn’t saved in the report or on the server.
              </small>
              <label className="retain">
                <input
                  type="checkbox"
                  checked={keep}
                  onChange={(e) => {
                    setKeep(e.target.checked);
                    if (!e.target.checked && key.current)
                      key.current.value = "";
                  }}
                />{" "}
                Keep key on this page for another company
              </label>
              <label>
                Company name or ticker
                <input
                  name="company"
                  defaultValue={
                    typeof window === "undefined"
                      ? ""
                      : (new URLSearchParams(location.search).get("company") ??
                        "")
                  }
                  required
                  maxLength={100}
                  placeholder="AAPL"
                />
              </label>
              <label>
                Reporting period
                <select name="year">
                  <option value="">Latest available annual filing</option>
                  {Array.from(
                    { length: 6 },
                    (_, i) => new Date().getFullYear() - i,
                  ).map((y) => (
                    <option key={y} value={y}>
                      Year ended in {y}
                    </option>
                  ))}
                </select>
              </label>
              <button className="primary" type="submit">
                Analyze company
              </button>
            </fieldset>
            {status && (
              <button type="button" onClick={() => active.current?.abort()}>
                Cancel
              </button>
            )}
          </form>
          <aside>
            <h3>Inside the report</h3>
            <p>
              Compare annual results, inspect liquidity and debt, and check
              management’s statements against SEC evidence.
            </p>
            <Link href="/examples">View a complete sample →</Link>
            <p className="fine">
              Completed reports are saved to your personal history. An
              interrupted analysis requires a new request and key.
            </p>
          </aside>
        </div>
      )}
      <p role="status">{status}</p>
      {error && <p role="alert">{error}</p>}
      {r && (
        <Result r={r} files={files} example={sample ? example : undefined} />
      )}
    </div>
  );
}
