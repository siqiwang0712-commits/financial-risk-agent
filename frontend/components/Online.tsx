"use client";
import Link from "next/link";
import { useEffect, useState, useRef, FormEvent } from "react";
import { Guardian } from "./Guardian";
import "./online.css";
type Files = Record<string, string>;
type Report = {
  id: string;
  filing: {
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
function bytes(s: string) {
  return Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
}
function Result({
  r,
  files,
  example,
}: {
  r: Report;
  files: Files;
  example: string;
}) {
  const { assessment: a, filing: f, management: m, certificate: c } = r;
  function save(k: string) {
    const link = document.createElement("a");
    const url = files[k]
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
    if (files[k]) setTimeout(() => URL.revokeObjectURL(url), 30000);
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
          <button type="button" key={k} onClick={() => save(k)}>
            {v}
          </button>
        ))}
      </div>
      <div className="brief">
        <div>
          <h3>Executive summary</h3>
          <p>{m.findings.join(" ")}</p>
        </div>
        <aside>
          <b>{a.final_decision}</b>
          <p>
            {m.coverage} of {m.total} core indicators available
            <br />
            {f.facts.filter((x) => x.context).length} of {f.facts.length}{" "}
            amounts matched to Inline XBRL
          </p>
        </aside>
      </div>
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
        indicates insufficient data.
      </p>
      <h3>Risk findings</h3>
      {a.triggered_rules.map((x) => (
        <div className="finding" key={x.rule_id}>
          <b>{x.rationale}</b>
          <p>
            {x.severity} priority · {x.rule_id} · {x.evidence.join(" · ")}
          </p>
        </div>
      ))}
      {!a.triggered_rules.length && (
        <p>No rule triggered on the available inputs.</p>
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
      <h3>Decision and evidence</h3>
      <p>
        Proposal <b>{a.proposed_decision}</b> · Assurance{" "}
        <b>{a.assurance.assurance_status}</b> · Final <b>{a.final_decision}</b>
      </p>
      <p>
        {a.assurance.reason_codes
          .map((x) => x.toLowerCase().replace(/_/g, " "))
          .join(" · ")}
      </p>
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
    [error, setError] = useState(""),
    [keep, setKeep] = useState(false);
  const active = useRef<AbortController | null>(null),
    key = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const ctl = new AbortController();
    setError("");
    setR(undefined);
    fetch(sample ? "/examples/" + example + ".json" : "/api/online", {
      signal: ctl.signal,
      cache: "no-store",
      redirect: "error",
    })
      .then((res) => res.json())
      .then((data) => {
        if (ctl.signal.aborted) return;
        if (sample) setR(data);
        else if (
          data.ready &&
          data.version === "0.5" &&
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
  }, [sample, example]);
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
      const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
      let pending = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        pending += value;
        const lines = pending.split("\n");
        pending = lines.pop()!;
        for (const line of lines) {
          const item = JSON.parse(line);
          if (item.error) {
            setError(item.error);
            return;
          }
          if (item.stage) setStatus(item.stage);
          if (item.files) {
            setR(JSON.parse(new TextDecoder().decode(bytes(item.files.json))));
            setFiles(item.files);
            return;
          }
        }
      }
      setError(
        "The response ended early. Check provider usage before retrying.",
      );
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
      <h1>{sample ? "Company reports" : "Analyze a company"}</h1>
      {sample ? (
        <div className="downloads">
          <button
            aria-pressed={example === "apple"}
            onClick={() => setExample("apple")}
          >
            Apple
          </button>
          <button
            aria-pressed={example === "home-depot"}
            onClick={() => setExample("home-depot")}
          >
            Home Depot
          </button>
          <Link href="/certificates">Insufficient evidence</Link>
          <Link href="/analyze">Run a new analysis →</Link>
        </div>
      ) : (
        <div className="entry">
          <form autoComplete="off" onSubmit={submit}>
            <fieldset disabled={!ready || !!status}>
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
              Reports stay in this tab. Download before leaving or starting
              another review.
            </p>
          </aside>
        </div>
      )}
      <p role="status">{status}</p>
      {error && <p role="alert">{error}</p>}
      {r && (
        <Result
          r={r}
          files={files}
          example={
            sample
              ? r.filing.cik === "0000320193"
                ? "apple"
                : "home-depot"
              : example
          }
        />
      )}
    </div>
  );
}
