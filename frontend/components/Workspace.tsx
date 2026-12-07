"use client";
import { useEffect, useRef, useState } from "react";
import { IntakePanel, type Selection } from "./IntakePanel";
import { request } from "../lib/api";
import { Guardian } from "./Guardian";

type Entry = { id: string; company: string; year: string; source: string; decision: string };
type Space = {
  role: string;
  user: string;
  analyses: Entry[];
  sec: boolean;
  provider: string;
  pdf_excerpts: boolean;
};
type Review = {
  id: string;
  snapshot_id: string;
  domain: string;
  status: string;
  rationale: string;
  evidence_ids: string[];
  resolution_evidence: string[];
  comments: { text?: string; reason?: string; author?: string; actor_id?: string }[];
  actions: { description: string; owner_id: string; due_date: string }[];
};
type Saved = {
  id: string;
  entity_id: string;
  created_at: string;
  management: { summary: string; findings: string[]; review: string[]; follow_up: string };
  assessment: {
    company: string;
    reporting_period: string;
    filing: {
      check?: { statement?: string; status?: string };
      source: string;
      url?: string;
      narrative: string;
      requests: number;
      period?: string;
    };
    final_decision: string;
    proposed_decision: string;
    assurance: { reason_codes: string[]; calibration_status: string };
    metrics: Record<
      string,
      { value: number | null; formula: string; missing_reason: string | null }
    >;
  };
  certificate: { certificate_hash: string; policy_version: string };
};
const cases = "enterprise/risk-cases";
const domains = [
  "liquidity",
  "solvency_leverage",
  "profitability",
  "cash_flow",
  "earnings_quality",
  "accounting_anomaly",
  "covenant_refinancing",
  "counterparty_concentration",
  "governance_audit",
  "business_going_concern",
  "disclosure_tension",
];
function Report({
  record,
  write,
  submit,
}: {
  record: Saved;
  write: boolean;
  submit: (url: string, body: object) => void;
}) {
  const { assessment: a, management: m, certificate: b } = record;
  const metrics = Object.entries(a.metrics).sort(
    ([, x], [, y]) => Number(x.value === null) - Number(y.value === null),
  );
  return (
    <section aria-label="Management report">
      <div className="eyebrow">
        Management report · {a.filing.source} · {a.filing.period || a.reporting_period}
      </div>
      <h2>
        {a.company} · {a.final_decision}
      </h2>
      <p>
        {m.summary} {m.follow_up}
      </p>
      <p>
        Proposal {a.proposed_decision} · {a.assurance.calibration_status}
      </p>
      {m.findings.map((text, i) => (
        <p key={i}>{text}</p>
      ))}
      <h3>Review priorities</h3>
      <ul>
        {m.review.slice(0, 3).map((t, i) => (
          <li key={i}>{t}</li>
        ))}
      </ul>
      <p>
        Disclosure review · {a.filing.narrative} · {a.filing.requests} logged requests
      </p>
      {a.filing.check?.statement && (
        <p>
          Statement date {a.filing.check.statement} · {a.filing.check.status?.replaceAll("_", " ")}
        </p>
      )}
      {a.filing.url && <a href={a.filing.url}>View SEC source</a>}
      <div className="actions">
        {[
          ["pdf", "Management PDF"],
          ["csv", "Metrics CSV"],
          ["json", "Analysis JSON"],
          ["certificate", "Certificate JSON"],
        ].map(([kind, name]) => (
          <a key={kind} href={"/api/v1/analyses/" + record.id + "/" + kind} download>
            {name}
          </a>
        ))}
      </div>
      {write && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            submit(cases, {
              snapshot_id: record.id,
              entity_id: record.entity_id,
              domain: data.get("domain"),
              rationale: data.get("note"),
            });
          }}
        >
          <div className="fields">
            <label>
              Review area
              <select name="domain">
                {domains.map((d) => (
                  <option key={d} value={d}>
                    {d.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Question for the reviewer
              <input name="note" required maxLength={500} />
            </label>
            <button>Request review</button>
          </div>
        </form>
      )}
      <h3>Financial indicators</h3>
      <p>
        Ratios are decimals.{" "}
        {a.filing.source === "PDF"
          ? "Check the currency and scale against the PDF."
          : "Amounts are in USD."}
      </p>
      {metrics
        .filter(([, v]) => v.value !== null)
        .map(([k, v]) => (
          <div className="reading" key={k}>
            <span>
              {k.replaceAll("_", " ")}
              <small>{v.formula}</small>
            </span>
            <strong>{v.value?.toLocaleString("en-US", { maximumFractionDigits: 6 })}</strong>
          </div>
        ))}
      <details>
        <summary>Missing indicators and evidence limits</summary>
        {metrics
          .filter(([, v]) => v.value === null)
          .map(([k, v]) => (
            <p key={k}>
              {k.replaceAll("_", " ")} · {v.missing_reason || "Unavailable"}
            </p>
          ))}
        <ul>
          {m.review.slice(3).map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      </details>
      <details>
        <summary>Technical audit and decision certificate</summary>
        <p>{a.assurance.reason_codes.join(" · ")}</p>
        <p>Policy {b.policy_version}</p>
        <p>Certificate digest · {b.certificate_hash}</p>
        <pre>{JSON.stringify(record, null, 2)}</pre>
      </details>
    </section>
  );
}
export function Workspace() {
  const [space, setSpace] = useState<Space>(),
    [queue, setQueue] = useState<Review[]>([]),
    [record, setRecord] = useState<Saved>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [notice, setNotice] = useState(""),
    [filter, setFilter] = useState("");
  const controller = useRef<AbortController | null>(null);
  function fail(e: unknown) {
    const message = e instanceof Error ? e.message : "Service unavailable.";
    if (message === "Sign in again.") {
      setSpace(undefined);
      setRecord(undefined);
      setQueue([]);
    }
    setError(
      e instanceof Error && e.name === "AbortError"
        ? "Request cancelled. Check recent reports before retrying."
        : message,
    );
  }
  async function refresh() {
    const [s, q] = await Promise.all([request<Space>("workspace"), request<Review[]>(cases)]);
    setSpace(s);
    setQueue(q);
  }
  useEffect(() => {
    fetch("/api/session", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((state) => {
        if (state?.active) return refresh();
      })
      .catch((e) => {
        if (e.message !== "Sign in again.") fail(e);
      });
  }, []);
  async function run(s: Selection) {
    const abort = new AbortController();
    controller.current = abort;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const data = new FormData();
      if (s.file) {
        data.set("file", s.file);
        data.set("company", s.company);
        data.set("fiscal_year", s.year);
        data.set("workspace", "true");
      }
      const result = await request<Saved>(
        s.file ? "documents/analyze" : "analyses",
        s.file
          ? data
          : {
              company: s.company,
              source: s.source,
              fiscal_year: s.year ? Number(s.year) : undefined,
            },
        s.key,
        abort.signal,
      );
      setRecord(result);
      setNotice("Report saved.");
      await refresh();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
      controller.current = null;
    }
  }
  async function submit(url: string, body: object) {
    setError("");
    setNotice("");
    try {
      await request(url, body);
      await refresh();
      setNotice("Review queue updated.");
    } catch (e) {
      fail(e);
    }
  }
  const write = space && ["admin", "risk_manager", "analyst"].includes(space.role);
  const review = space && ["admin", "risk_manager", "reviewer"].includes(space.role);
  const load = (id: string) => {
    setError("");
    setNotice("");
    request<Saved>("analyses/" + id)
      .then(setRecord)
      .catch(fail);
  };
  return (
    <div className="wrap content desk">
      <header className="intro">
        <div className="eyebrow">Private workspace {space && "· " + space.role}</div>
        <h1>Financial review</h1>
        {space && (
          <button
            disabled={busy}
            onClick={async () => {
              const r = await fetch("/api/session", { method: "DELETE" });
              if (r.ok) location.reload();
              else setError("Sign-out failed. Close this browser.");
            }}
          >
            Sign out
          </button>
        )}
      </header>
      {error && (
        <p className="problem" role="alert">
          {error}
        </p>
      )}
      {notice && <p role="status">{notice}</p>}
      {!space ? (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const code = String(new FormData(form).get("code"));
            form.reset();
            setError("");
            try {
              const r = await fetch("/api/session", {
                method: "POST",
                headers: { "x-workspace-login": code },
              });
              if (!r.ok) throw new Error("Check your workspace sign-in code.");
              await refresh();
            } catch (e) {
              fail(e);
            }
          }}
        >
          <p>
            <Guardian size={40} /> Use the sign-in code supplied by your administrator or local
            launcher.
          </p>
          <label>
            Workspace sign-in code
            <input
              name="code"
              type="password"
              autoComplete="current-password"
              required
              maxLength={43}
            />
          </label>
          <button className="primary">Sign in</button>
        </form>
      ) : (
        <div className="deskColumns">
          <div>
            {write && record && (
              <button
                onClick={() => {
                  setRecord(undefined);
                  setNotice("");
                  setError("");
                }}
              >
                New analysis
              </button>
            )}
            {write && !record && (
              <IntakePanel
                sec={space.sec}
                disclose={space.pdf_excerpts && space.provider !== "mock"}
                run={run}
                busy={busy}
                cancel={() => controller.current?.abort()}
              />
            )}
            {record ? (
              <Report key={record.id} record={record} write={!!write} submit={submit} />
            ) : (
              <p>Open a saved report to check its evidence and download the certificate.</p>
            )}
          </div>
          <aside>
            <h2>Saved reports</h2>
            {!space.analyses.length ? (
              <p>No analyses saved yet.</p>
            ) : (
              <>
                <label>
                  Company
                  <select value={filter} onChange={(e) => setFilter(e.target.value)}>
                    <option value="">All companies</option>
                    {Array.from(new Set(space.analyses.map((r) => r.company))).map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </label>
                {space.analyses
                  .filter((r) => !filter || filter === r.company)
                  .map((r) => (
                    <button className="saved" disabled={busy} key={r.id} onClick={() => load(r.id)}>
                      {r.company} · {r.year}
                      <small>
                        {r.source} · {r.decision}
                      </small>
                    </button>
                  ))}
              </>
            )}
            <h2>Review queue</h2>
            {!queue.length && <p>No cases submitted.</p>}
            {queue.map((q) => {
              const path = cases + "/" + q.id + "/";
              const next: Record<string, string> = {
                detected: "open",
                open: "under_review",
                under_review: "mitigating",
                mitigating: "under_review",
              };
              return (
                <details key={q.id}>
                  <summary>
                    {space.analyses.find((r) => r.id === q.snapshot_id)?.company} ·{" "}
                    {q.domain.replaceAll("_", " ")} · {q.status.replaceAll("_", " ")}
                  </summary>
                  <p>{q.rationale}</p>
                  {space.analyses.some((r) => r.id === q.snapshot_id) && (
                    <button disabled={busy} onClick={() => load(q.snapshot_id)}>
                      Open report
                    </button>
                  )}
                  {q.comments.map((c, i) => (
                    <p key={i}>
                      {c.author || c.actor_id} · {c.text || c.reason}
                    </p>
                  ))}
                  {q.actions.map((a, i) => (
                    <p key={i}>
                      {a.owner_id} · {a.description} · {a.due_date}
                    </p>
                  ))}
                  {write && (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        submit(path + "actions", {
                          ...Object.fromEntries(new FormData(e.currentTarget)),
                          owner_id: space.user,
                        });
                      }}
                    >
                      <label>
                        My follow-up
                        <input name="description" required maxLength={500} />
                      </label>
                      <label>
                        Due date
                        <input name="due_date" required type="date" />
                      </label>
                      <button>Assign to me</button>
                    </form>
                  )}
                  {review && (
                    <>
                      {next[q.status] && (
                        <button
                          onClick={() => submit(path + "transition", { target: next[q.status] })}
                        >
                          Move to {next[q.status].replaceAll("_", " ")}
                        </button>
                      )}
                      {q.evidence_ids
                        .filter((id) => !q.resolution_evidence.includes(id))
                        .map((id) => (
                          <button
                            key={id}
                            onClick={() =>
                              submit(path + "resolution-evidence", { evidence_id: id })
                            }
                          >
                            Attach {id}
                          </button>
                        ))}
                      {q.resolution_evidence.length > 0 &&
                        ["mitigating", "under_review"].includes(q.status) && (
                          <button
                            onClick={() => submit(path + "transition", { target: "resolved" })}
                          >
                            Resolve
                          </button>
                        )}
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          const data = new FormData(e.currentTarget);
                          const text = data.get("text");
                          if (data.get("action") === "reopen")
                            submit(path + "reopen", { reason: text });
                          else submit(path + "comments", { text });
                        }}
                      >
                        <label>
                          Findings
                          <input name="text" maxLength={2000} required />
                        </label>
                        {["resolved", "accepted"].includes(q.status) && (
                          <label>
                            <input name="action" type="checkbox" value="reopen" /> Reopen with
                            reason
                          </label>
                        )}
                        <button>Record findings</button>
                      </form>
                    </>
                  )}
                </details>
              );
            })}
          </aside>
        </div>
      )}
    </div>
  );
}
