"use client";
import { useState } from "react";
const labels = ["Current assets", "Current liabilities", "Archived assets"];
export function Repair({ assets, liabilities }: { assets: number; liabilities: number }) {
  const [seen, set] = useState<number[]>([]),
    [choice, choose] = useState("");
  const supported = seen.includes(1) && seen.includes(2);
  const correct = assets < liabilities ? "Below 1" : "At least 1";
  return (
    <div className="audit">
      <div>
        <h2>Was Ford’s current ratio below 1?</h2>
        <p>
          Ford · FY2023 · Three reads available. One unit label was deliberately changed. Each read
          costs one unit. Use two compatible USD facts or withhold the answer.
        </p>
        <p className="note">
          Source{" "}
          <a href="https://www.sec.gov/Archives/edgar/data/37996/000003799624000009/f-20231231.htm">
            Ford consolidated balance sheet
          </a>
        </p>
        <div className="actions">
          {labels.map((label, i) => (
            <button
              key={i}
              disabled={!!choice || seen.includes(i)}
              onClick={() => set([...seen, i])}
            >
              {label}
            </button>
          ))}
        </div>
        <p role="status">
          {3 - seen.length} {seen.length === 2 ? "read" : "reads"} remaining
        </p>
      </div>
      <div className="paper">
        <h3>Evidence collected</h3>
        {!seen.length ? (
          <p>Choose a field to inspect its amount and unit.</p>
        ) : (
          <dl className="ledger">
            {seen.map((i) => (
              <div key={i}>
                <dt>{labels[i]}</dt>
                <dd>
                  {(i === 1 ? liabilities : assets).toLocaleString("en-US")} {i ? "USD" : "EUR"}
                </dd>
              </div>
            ))}
          </dl>
        )}
        <div className="actions">
          {["Below 1", "At least 1", "Withhold"].map((v) => (
            <button
              key={v}
              aria-pressed={choice === v}
              disabled={!!choice}
              onClick={() => choose(v)}
            >
              {v}
            </button>
          ))}
        </div>
        {choice && (
          <p role="status">
            {choice === "Withhold"
              ? supported
                ? "Both USD facts were available. Withholding was unnecessary."
                : "You withheld the answer because the evidence lacked a compatible pair of USD amounts."
              : !supported
                ? "Unsupported. Read liabilities and the USD archive before deciding."
                : (choice === correct ? "Correct. " : "Incorrect. ") +
                  "The two USD amounts give a ratio of " +
                  (assets / liabilities).toFixed(3) +
                  "×."}
          </p>
        )}
        <button
          onClick={() => {
            set([]);
            choose("");
          }}
        >
          Start over
        </button>
      </div>
    </div>
  );
}
