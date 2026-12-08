"use client";
import Link from "next/link";
import { useState, useEffect, FormEvent } from "react";
import { account, Account } from "../lib/account";
import { Online } from "./Online";
import "./personal.css";
const titles: Record<string, string> = {
  login: "Sign in",
  signup: "Create an account",
  recover: "Recover your account",
  dashboard: "Your research",
  history: "Assessment history",
  compare: "Compare companies",
  watchlist: "Watchlist",
  settings: "Account settings",
  analyze: "Start analysis",
  reports: "Saved assessment",
};
const tabs = [
  "dashboard",
  "analyze",
  "history",
  "watchlist",
  "compare",
  "settings",
];
const message = (e: unknown) =>
  e instanceof Error ? e.message : "Please try again.";
export function Personal({ page, id }: { page: string; id?: string }) {
  const guest = ["signup", "login", "recover"].includes(page);
  const [user, setUser] = useState<Account>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [code, setCode] = useState(""),
    [query, setQuery] = useState(""),
    [rating, setRating] = useState(""),
    [reverse, setReverse] = useState(false),
    [info, setInfo] = useState("");
  useEffect(() => {
    if (guest) return;
    let active = true;
    const refresh = () =>
      account("session")
        .then((r) => {
          if (active) {
            setUser(r);
            setError("");
          }
        })
        .catch((e) => {
          if (active) {
            setError(message(e));
            setUser(undefined);
          }
        });
    refresh();
    const timer = setInterval(() => {
      if (!document.hidden && ["history", "dashboard"].includes(page))
        refresh();
    }, 30000);
    const leave = () => {
      active = false;
      setCode("");
      setUser(undefined);
    };
    window.addEventListener("pagehide", leave);
    const back = (e: PageTransitionEvent) => {
      if (e.persisted) location.reload();
    };
    window.addEventListener("pageshow", back);
    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("pagehide", leave);
      window.removeEventListener("pageshow", back);
    };
  }, [page, guest]);
  async function act(op: string, body: Record<string, unknown> = {}) {
    if (busy) return;
    setBusy(true);
    setError("");
    setInfo("");
    try {
      const r = await account(op, body);
      if (r.recovery) setCode(r.recovery);
      else if (op === "login") location.replace("/dashboard");
      else if (op === "logout" || op === "delete-account")
        location.replace("/login");
      else if (op === "password") setInfo("Password updated.");
      else if (op === "export") {
        const url = URL.createObjectURL(
          new Blob([JSON.stringify(r)], { type: "application/json" }),
        );
        const a = document.createElement("a");
        a.href = url;
        a.download = "finrisk-account.json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
      } else setUser(r);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  function form(op: string) {
    return (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      const f = e.currentTarget;
      const data = Object.fromEntries(new FormData(f));
      if (
        op === "delete-account" &&
        !confirm(
          "Delete your account, saved reports and watchlist permanently?",
        )
      )
        return;
      void act(op, { ...data, consent: data.consent === "on" });
      f.reset();
    };
  }
  const password = (
    <label>
      New password
      <input
        required
        type="password"
        autoComplete="new-password"
        minLength={12}
        maxLength={256}
        name="password"
      />
      <small>
        At least 12 characters. Avoid common phrases and your username.
      </small>
    </label>
  );
  const current = (
    <label>
      Current password
      <input
        type="password"
        name="current"
        autoComplete="current-password"
        required
      />
    </label>
  );
  const jobs = (user?.jobs ?? []).filter(
    (j) =>
      j.company.toLowerCase().includes(query.toLowerCase()) &&
      (!rating || j.rating === rating),
  );
  if (reverse) jobs.reverse();
  if (guest)
    return (
      <section className="wrap personal narrow">
        <div className="eyebrow">FinRisk · Personal workspace</div>
        <h1>{titles[page]}</h1>
        {code ? (
          <>
            <h2>Save your recovery code</h2>
            <p>
              This code is shown once. Keep it separate from your password.
              You’ll need it to reset your password without email.
            </p>
            <code className="recovery">{code}</code>
            <button
              onClick={() => {
                setCode("");
                location.replace(page === "signup" ? "/dashboard" : "/login");
              }}
            >
              I saved my code
            </button>
          </>
        ) : (
          <>
            <form onSubmit={form(page)}>
              <label>
                Username
                <input
                  required
                  autoComplete="username"
                  name="username"
                  pattern="[a-zA-Z0-9_]{3,32}"
                  maxLength={32}
                  minLength={3}
                />
                <small>3–32 letters, numbers or underscores</small>
              </label>
              {page === "recover" && (
                <label>
                  One-time recovery code
                  <input
                    required
                    name="recovery"
                    type="password"
                    autoComplete="off"
                  />
                </label>
              )}
              {page === "login" ? (
                <label>
                  Password
                  <input
                    required
                    type="password"
                    autoComplete="current-password"
                    name="password"
                  />
                </label>
              ) : (
                password
              )}
              {page === "signup" && (
                <label className="consent">
                  <input required type="checkbox" name="consent" /> I accept the{" "}
                  <Link href="/terms">terms</Link> and{" "}
                  <Link href="/privacy">privacy policy</Link>.
                </label>
              )}
              <button disabled={busy}>
                {busy ? "Please wait…" : titles[page]}
              </button>
            </form>
            {error && <p role="alert">{error}</p>}
            <nav>
              {page !== "login" && <a href="/login">Sign in</a>}
              {page !== "signup" && <a href="/signup">Create an account</a>}
              {page === "login" && (
                <a href="/forgot-password">Forgot password?</a>
              )}
              <Link href="/examples">Public reports</Link>
            </nav>
          </>
        )}
      </section>
    );
  if (!user)
    return (
      <section className="wrap personal narrow">
        <h1>{titles[page]}</h1>
        {error ? (
          <>
            <p role="alert">{error}</p>
            <nav>
              <a href="/login">Sign in</a>
              <a href="/signup">Create an account</a>
              <Link href="/examples">Read public reports</Link>
            </nav>
          </>
        ) : (
          <p role="status">Checking session…</p>
        )}
      </section>
    );
  return (
    <div className="wrap personal">
      <nav>
        {tabs.map((t) => (
          <a
            aria-current={t === page ? "page" : undefined}
            key={t}
            href={"/" + t}
          >
            {titles[t]}
          </a>
        ))}
        <button onClick={() => act("logout")}>Sign out</button>
      </nav>
      {error && <p role="alert">{error}</p>}
      {info && <p role="status">{info}</p>}
      {page === "analyze" || page === "reports" ? (
        <Online savedId={id} />
      ) : (
        <>
          <div className="eyebrow">{user.username} · FinRisk</div>
          <h1>{titles[page]}</h1>
          {page === "settings" ? (
            <>
              <form onSubmit={form("password")}>
                {current}
                {password}
                <button disabled={busy}>Change password</button>
              </form>
              <button onClick={() => act("export")}>
                Export personal data
              </button>
              <h2>Delete account</h2>
              <form onSubmit={form("delete-account")}>
                {current}
                <button disabled={busy}>Delete permanently</button>
              </form>
            </>
          ) : page === "watchlist" ? (
            <>
              <form onSubmit={form("watch")}>
                <label>
                  Ticker or CIK
                  <input name="symbol" required maxLength={12} />
                </label>
                <button disabled={busy}>Add company</button>
              </form>
              {user.watchlist.map((symbol) => (
                <div className="job" key={symbol}>
                  <a href={"/analyze?company=" + encodeURIComponent(symbol)}>
                    {symbol}
                  </a>
                  <button onClick={() => act("unwatch", { symbol })}>
                    Remove
                  </button>
                </div>
              ))}
            </>
          ) : (
            <>
              {page === "dashboard" && (
                <p>
                  {
                    new Set(jobs.filter((j) => j.rating).map((j) => j.company))
                      .size
                  }{" "}
                  companies · {jobs.filter((j) => j.rating).length} saved
                  assessments · {user.watchlist.length} watched
                </p>
              )}
              {page === "history" && (
                <nav>
                  <input
                    aria-label="Filter company"
                    placeholder="Filter company"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                  <select
                    aria-label="Filter rating"
                    value={rating}
                    onChange={(e) => setRating(e.target.value)}
                  >
                    <option value="">All ratings</option>
                    {Array.from(
                      new Set(user.jobs.map((j) => j.rating).filter(Boolean)),
                    ).map((r) => (
                      <option key={r}>{r}</option>
                    ))}
                  </select>
                  <button onClick={() => setReverse(!reverse)}>
                    {reverse ? "Oldest first" : "Newest first"}
                  </button>
                </nav>
              )}
              {page === "compare" ? (
                <Compare jobs={user.jobs} />
              ) : (
                <>
                  {!jobs.length && (
                    <p>
                      No matching assessments.{" "}
                      <Link href="/analyze">Start an analysis</Link> or{" "}
                      <Link href="/examples">read a public report</Link>.
                    </p>
                  )}
                  {jobs
                    .slice(0, page === "dashboard" ? 10 : 500)
                    .map((j, i) => {
                      const previous = jobs
                        .slice(i + 1)
                        .find((k) => k.company === j.company && k.rating);
                      return (
                        <div className="job" key={j.id}>
                          <div>
                            {j.rating ? (
                              <a href={"/reports/" + j.id}>{j.company}</a>
                            ) : (
                              j.company
                            )}
                            <small>
                              {j.created.slice(0, 10)} · {j.stage}
                            </small>
                          </div>
                          <div>
                            {j.rating} {j.score ?? ""}
                            {previous && j.rating && (
                              <small>Previous review · {previous.rating}</small>
                            )}
                          </div>
                          {!j.rating &&
                            !["Failed", "Interrupted", "Cancelled"].includes(
                              j.stage,
                            ) && (
                              <button
                                onClick={() => act("cancel", { id: j.id })}
                              >
                                Cancel
                              </button>
                            )}
                          <a
                            href={
                              "/analyze?company=" +
                              encodeURIComponent(j.company)
                            }
                          >
                            Reanalyze
                          </a>
                          <button
                            onClick={() =>
                              confirm("Remove this assessment?") &&
                              act("remove", { id: j.id })
                            }
                          >
                            Delete
                          </button>
                        </div>
                      );
                    })}
                </>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
type Snapshot = {
  company: { name: string };
  filing: { period: string };
  risk_assessment: { rating: string; score: number | null };
  financial_metrics: Record<string, number | null>;
};
function Compare({ jobs }: { jobs: Account["jobs"] }) {
  const [rows, setRows] = useState<Snapshot[]>([]),
    [error, setError] = useState("");
  async function compare(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const ids = new FormData(e.currentTarget).getAll("id");
    if (ids[0] === ids[1]) {
      setError("Choose two different reports.");
      return;
    }
    try {
      const results = await Promise.all(
        ids.map((id) => account("get", { id })),
      );
      setRows(
        results.map((x) =>
          JSON.parse(
            new TextDecoder().decode(
              Uint8Array.from(atob(x.files!.json), (c) => c.charCodeAt(0)),
            ),
          ),
        ),
      );
      setError("");
    } catch (e) {
      setError(message(e));
    }
  }
  return (
    <>
      <form onSubmit={compare}>
        {[1, 2].map((i) => (
          <label key={i}>
            Assessment {i}
            <select name="id" required>
              <option value="">Choose a report</option>
              {jobs
                .filter((j) => j.rating)
                .map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.company} · {j.created.slice(0, 16)}
                  </option>
                ))}
            </select>
          </label>
        ))}
        <button>Compare</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {rows.length === 2 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Annual period</th>
                {rows.map((r, i) => (
                  <th key={i}>
                    {r.company.name} · {r.filing.period}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <th>Observed risk</th>
                {rows.map((r, i) => (
                  <td key={i}>
                    {r.risk_assessment.rating} {r.risk_assessment.score}
                  </td>
                ))}
              </tr>
              {Object.keys(rows[0].financial_metrics).map((k) => (
                <tr key={k}>
                  <th>{k.replaceAll("_", " ")}</th>
                  {rows.map((r, i) => (
                    <td key={i}>
                      {r.financial_metrics[k]?.toLocaleString("en-US", {
                        maximumFractionDigits: 4,
                      }) ?? "—"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
