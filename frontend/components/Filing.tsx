"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import researchData from "../lib/research.json";
const { filings } = researchData;
import coreData from "../lib/core.json";
const { cases } = coreData;
import { useState } from "react";
const issuers = [...new Set(filings.map((r) => r.ticker))];
export function Filing() {
  const requested = useSearchParams().get("accession");
  const row = filings.find((f) => f.accession === requested) ?? filings[0];
  function change(id: string) {
    history.pushState(null, "", "?accession=" + id);
  }
  return (
    <section>
      {requested && requested !== row.accession && (
        <p role="alert" className="warning">
          Unknown accession. Showing the first filing in the cache.
        </p>
      )}
      <div className="cols">
        <label>
          Company ticker
          <select
            value={row.ticker}
            onChange={(ev) => change(filings.find((f) => f.ticker === ev.target.value)!.accession)}
          >
            {issuers.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <label>
          Filing · cache date
          <select value={row.accession} onChange={(ev) => change(ev.target.value)}>
            {filings
              .filter((f) => f.ticker === row.ticker)
              .map((f) => (
                <option key={f.accession} value={f.accession}>
                  {f.period} · {f.accession}
                </option>
              ))}
          </select>
        </label>
      </div>
      <p className="crosslinks">
        Statement checks{" "}
        {filings
          .filter((f) => f.check)
          .map((f) => (
            <Link key={f.accession} href={"/filings?accession=" + f.accession}>
              {f.ticker} {f.period.slice(0, 4)}
            </Link>
          ))}
      </p>
      <Audit row={row} key={row.accession} />
    </section>
  );
}
function Audit({ row }: { row: (typeof filings)[number] }) {
  const [reads, set] = useState(Math.min(2, row.values.length));
  const record = cases.find((c) => c.accession === row.accession);
  const [a, b] = row.values;
  const complete = reads === 2 && a != null && b != null && b !== 0;
  const mismatch = row.check?.status === "DATE_MISMATCH";
  return (
    <div className="audit">
      <div className="paper">
        <h2>{row.ticker} · Balance sheet</h2>
        <p className="muted">USD · Consolidated current amounts</p>
        <table>
          <thead>
            <tr>
              <th>Concept</th>
              <th>Amount (USD)</th>
            </tr>
          </thead>
          <tbody>
            {["AssetsCurrent", "LiabilitiesCurrent"].map((key, i) => (
              <tr key={key}>
                <th>{key}</th>
                <td>
                  {i >= row.values.length
                    ? "Not in cache"
                    : reads <= i
                      ? "Unread"
                      : (row.values[i]?.toLocaleString("en-US") ?? "Missing")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="actions">
          <button disabled={reads >= row.values.length} onClick={() => set(reads + 1)}>
            Read next fact
          </button>
          <button onClick={() => set(0)}>Clear reads</button>
        </div>
        <small>
          {reads} of {row.values.length} available {row.values.length === 1 ? "read" : "reads"} used
        </small>
        <output className="result">
          {complete ? (a / b).toFixed(3) + "×" : "Ratio unavailable"}
        </output>
        <p>
          {complete
            ? "Current assets divided by current liabilities. This calculation describes the cache only."
            : reads === row.values.length
              ? "The source lacks a usable amount. No further reads are available."
              : "Read both facts to calculate the current ratio."}
        </p>
      </div>
      <div>
        <h2>Source review</h2>
        <dl className="ledger">
          <div>
            <dt>Issuer CIK</dt>
            <dd>{row.cik}</dd>
          </div>
          <div>
            <dt>Accession</dt>
            <dd>
              <a href={row.url}>{row.accession}</a>
            </dd>
          </div>
          <div>
            <dt>Cache date</dt>
            <dd>{row.period}</dd>
          </div>
          <div>
            <dt>Statement date</dt>
            <dd>
              {row.check ? <a href={row.check.document}>{row.check.statement}</a> : "Not checked"}
            </dd>
          </div>
        </dl>
        {mismatch ? (
          <p className="warning">
            Date mismatch. The amounts agree, but the cache date differs from the filing. Withhold
            any exact-date conclusion until the dates are reconciled.
          </p>
        ) : (
          <p>
            {row.check?.status === "TWO_TOTALS_MATCH"
              ? "Both totals and the date agree with the original balance sheet."
              : "This record has no separate statement check."}
          </p>
        )}
        <p>
          {row.values.length === 2
            ? "Both inputs depend on this filing. Removing it invalidates the ratio."
            : "This cache entry cannot supply both inputs."}{" "}
          The ratio alone cannot authorize a decision.
        </p>
        {record ? (
          <Link href={"/certificates?case=" + record.id}>
            Inspect the saved decision · {record.full} →
          </Link>
        ) : (
          <p className="note">No certificate is bundled for this filing.</p>
        )}
        <details>
          <summary>Source digest</summary>
          <code>{row.version}</code>
        </details>
      </div>
    </div>
  );
}
