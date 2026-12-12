"use client";
import Link from "next/link";
import { useEffect, useState, useRef, FormEvent } from "react";
import { Guardian } from "./Guardian";
import {
  bytes,
  readAnnual,
  comparisonSources,
  reviewPriorities,
  ruleEvidence,
  type AnnualReport as Report,
} from "../lib/annual.mjs";
import { release } from "../lib/project";
import "./online.css";
type Files = Record<string, string>;
const reasons: Record<string, string> = {
  EVIDENCE_FRAGILITY_HIGH: "The outcome depends on a small set of evidence.",
  DISTRIBUTION_VALIDITY_UNKNOWN:
    "It is unclear whether the reference data fits this company.",
  ASSURANCE_POLICY_UNCALIBRATED: "The decision policy is uncalibrated.",
};
const names = {
  pdf: "PDF report",
  csv: "Metrics CSV",
  json: "Analysis JSON",
  certificate: "Certificate JSON",
};
function Comparison({ report }: { report: Report }) {
  const { filing, assessment } = report;
  return (
    <section className="comparison" aria-label="Financial overview">
      <div className="columnLabels" aria-hidden="true">
        <span>Indicator</span>
        <span>{filing.period}</span>
        <span>{filing.previous?.period ?? "Previous"}</span>
        <span>Change</span>
      </div>
      {report.overview.map(([label, current, prior, delta]) => {
        const key = label.toLowerCase().replaceAll(" ", "_");
        const metric = assessment.metrics[key];
        const currency = current.endsWith(" USD m");
        const growth = assessment.metrics[key + "_growth"]?.value;
        const facts = comparisonSources(report, key, prior !== "—");
        return (
          <details key={key}>
            <summary>
              <span>
                {label}
                {currency && <small> · USD m</small>}
              </span>
              <span>
                <span className="sr">{filing.period} </span>
                {current.replace(" USD m", "")}
              </span>
              <span>
                <span className="sr">
                  {filing.previous?.period ?? "Previous"}{" "}
                </span>
                {prior.replace(" USD m", "")}
              </span>
              <span>
                <span className="sr">Change </span>
                {delta.replace(" USD m", "")}
              </span>
            </summary>
            <div className="sourcePanel">
              {metric && <p>{metric.formula.replaceAll("_", " ")}</p>}
              {key === "total_debt" &&
                filing.derivations
                  .filter((line) => line.includes("debt"))
                  .map((line) => <p key={line}>{line.replaceAll("_", " ")}</p>)}
              {growth != null && prior !== "—" && (
                <p>
                  Year-over-year change <b>{(growth * 100).toFixed(1)}%</b>
                </p>
              )}
              {facts.length === 0 && (
                <p>No matching source amount available.</p>
              )}
              {facts.map((fact, i) => (
                <div className="fact" key={i}>
                  <time>{fact.end}</time>
                  <div>
                    <a href={fact.url}>{fact.concept}</a>
                    <small>
                      {fact.context
                        ? "Inline XBRL · " + fact.context
                        : "SEC Company Facts · Unmatched"}
                    </small>
                  </div>
                  <b>
                    {fact.amount.toLocaleString("en-US")} {fact.unit}
                  </b>
                </div>
              ))}
            </div>
          </details>
        );
      })}
    </section>
  );
}

function Finding({
  rule,
}: {
  rule: Report["assessment"]["triggered_rules"][number];
}) {
  return (
    <div className="finding">
      <b>{rule.rationale}</b>
      <p>{ruleEvidence(rule.evidence)}</p>
      <small>
        {rule.rule_id} · {rule.severity} priority
      </small>
    </div>
  );
}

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
  const priorities = reviewPriorities(a.triggered_rules);
  const remaining = a.triggered_rules.filter((x) => !priorities.includes(x));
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
      <div className="brief">
        <div>
          <h3>Review priorities</h3>
          {priorities.map((rule) => (
            <Finding key={rule.rule_id} rule={rule} />
          ))}
          {!priorities.length && (
            <p>No rule triggered on the available inputs.</p>
          )}
          {remaining.length > 0 && (
            <details>
              <summary>Other findings ({remaining.length})</summary>
              {remaining.map((rule) => (
                <Finding key={rule.rule_id} rule={rule} />
              ))}
            </details>
          )}
        </div>
        <aside>
          <div className="eyebrow">Final decision</div>
          <h3>{a.final_decision.replaceAll("_", " ")}</h3>
          <ul>
            {a.assurance.reason_codes.map((code) => (
              <li key={code}>
                {reasons[code] ?? code.toLowerCase().replaceAll("_", " ")}
              </li>
            ))}
          </ul>
          <small>
            {m.coverage} of {m.total} core indicators available
            <br />
            {f.facts.filter((x) => x.context).length} of {f.facts.length}{" "}
            amounts matched to Inline XBRL
          </small>
        </aside>
      </div>
      <p className="fine">
        <a href={f.url}>SEC filing {f.accession}</a> · CIK {f.cik} · Reviewed{" "}
        {c.created_at.slice(0, 10)}
      </p>
      <div className="downloads">
        {Object.entries(names).map(([k, v]) => (
          <button type="button" key={k} onClick={() => save(k)}>
            {v}
          </button>
        ))}
      </div>
      <h3>Financial overview</h3>
      <p className="fine">
        Open an indicator to see source amounts. USD m means millions, pp means
        percentage points and a dash marks a missing or non-comparable figure.
        Turnover days use ending balances if opening balances are missing.
      </p>
      <Comparison report={r} />
      <details>
        <summary>Year-over-year highlights</summary>
        <ul>
          {m.findings.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </details>
      <details>
        <summary>Financial screens ({a.models.length})</summary>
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
      </details>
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
      <h3>Evidence checks</h3>
      <p>
        Proposal <b>{a.proposed_decision}</b> · Assurance{" "}
        <b>{a.assurance.assurance_status}</b>
      </p>
      <p className="fine">{a.assurance.reason_codes.join(" · ")}</p>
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
export function Online({ sample = false }: { sample?: boolean }) {
  const [ready, setReady] = useState(false),
    [example, setExample] = useState("apple"),
    [r, setR] = useState<Report>(),
    [files, setFiles] = useState<Files>({}),
    [provider, setProvider] = useState("openai"),
    [status, setStatus] = useState(""),
    [error, setError] = useState("");
  const active = useRef<AbortController | null>(null),
    key = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const ctl = new AbortController();
    setError("");
    setReady(false);
    setR(undefined);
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
          "v" + data.runtime === release &&
          (location.protocol === "https:" || location.hostname === "127.0.0.1")
        )
          setReady(true);
        else
          setError(
            "Live review is unavailable for this version. You can still explore sample reports.",
          );
      })
      .catch(() => {
        if (!ctl.signal.aborted)
          setError(
            sample
              ? "Could not load the report. Reload to retry."
              : "Could not reach the live review service. Sample reports are still available.",
          );
      });
    return () => {
      ctl.abort();
      active.current?.abort();
    };
  }, [sample, example]);
  useEffect(() => {
    const clear = () => {
      if (key.current) key.current.value = "";
      active.current?.abort();
    };
    window.addEventListener("pagehide", clear);
    return () => window.removeEventListener("pagehide", clear);
  }, []);
  function selectExample(slug: string) {
    if (slug === example) return;
    setR(undefined);
    setExample(slug);
  }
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
      key.current.value = "";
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
      {!sample && (
        <div className="eyebrow">
          <Guardian size={32} /> FinRisk · Public filings
        </div>
      )}
      <h1>{sample ? "Company reports" : "Analyze a company"}</h1>
      {sample ? (
        <div className="downloads">
          <button
            aria-pressed={example === "apple"}
            onClick={() => selectExample("apple")}
          >
            Apple
          </button>
          <button
            aria-pressed={example === "home-depot"}
            onClick={() => selectExample("home-depot")}
          >
            Home Depot
          </button>
          <Link href="/analyze">Run a new analysis →</Link>
        </div>
      ) : (
        <div className="entry">
          <form autoComplete="off" onSubmit={submit}>
            <fieldset disabled={!ready || !!status}>
              <label>
                Company name or ticker
                <input
                  name="company"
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
              <label>
                Model provider
                <select
                  value={provider}
                  onChange={(e) => {
                    if (key.current) key.current.value = "";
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
                billable review. The field clears on submission.
              </small>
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
            {error && <p role="alert">{error}</p>}
            <h3>Inside the report</h3>
            <p>
              Compare annual results, inspect liquidity and debt, and check
              management’s statements against SEC evidence.
            </p>
            <Link href="/examples">View a complete sample →</Link>
            <p className="fine">
              Reports stay in this tab. Download before leaving or starting
              another review.
            </p>
          </aside>
        </div>
      )}
      <p role="status">{sample && !r && !error ? "Loading report…" : status}</p>
      {sample && error && <p role="alert">{error}</p>}
      {r && (
        <Result
          r={r}
          files={files}
          key={r.id}
          example={sample ? example : undefined}
        />
      )}
    </div>
  );
}
