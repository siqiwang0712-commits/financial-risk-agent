"use client";
import { useState } from "react";

export type Selection = { company: string; year: string; source: string; file?: File; key: string };
export function IntakePanel({
  sec,
  disclose,
  run,
  busy,
  cancel,
}: {
  sec: boolean;
  disclose: boolean;
  run: (s: Selection) => void;
  busy: boolean;
  cancel: () => void;
}) {
  const [source, setSource] = useState(sec ? "sec" : "cache"),
    [selection, setSelection] = useState<Selection>();
  const pdf = source === "PDF";
  return (
    <section>
      <h2>New analysis</h2>
      <form
        hidden={!!selection}
        onSubmit={(e) => {
          e.preventDefault();
          const data = new FormData(e.currentTarget);
          setSelection({
            company: String(data.get("company")).trim(),
            year: String(data.get("year")),
            source,
            file: pdf ? (data.get("file") as File) : undefined,
            key: crypto.randomUUID(),
          });
        }}
      >
        <div className="fields">
          <label>
            Source
            <select value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="sec" disabled={!sec}>
                SEC annual filing{!sec ? " (contact required)" : ""}
              </option>
              <option value="cache">Historical cache</option>
              <option value="PDF">Upload PDF</option>
            </select>
          </label>
          <label>
            {pdf ? "Company name" : "Company, ticker or CIK"}
            <input
              name="company"
              required
              maxLength={160}
              pattern=".*\S.*"
              placeholder={pdf ? "Name on the filing" : "e.g. AAPL"}
            />
          </label>
          <label>
            Year ending
            <input
              name="year"
              type="number"
              min={1900}
              max={2100}
              required={pdf}
              placeholder={pdf ? "Required" : "Latest available"}
            />
          </label>
        </div>
        {pdf && (
          <label>
            Searchable financial statement
            <input name="file" type="file" required accept=".pdf,application/pdf" />
          </label>
        )}
        <p>
          {pdf
            ? disclose
              ? "The model provider may receive up to eight short excerpts. Upload only authorized documents."
              : "External PDF review is off. The service extracts text locally and saves the analysis in your organization."
            : source === "sec"
              ? "FinRisk checks annual USD facts against the filing accession. Amendments may have fewer fields."
              : "The cache covers selected issuers in 2021–23. It contains only current assets and liabilities."}
        </p>
        <button className="primary">Confirm selection</button>
      </form>
      {selection && (
        <>
          <p>
            <strong>{selection.company}</strong> · {selection.year || "Latest available"} ·{" "}
            {selection.file?.name || source}
          </p>
          <p>
            Check the company and period. This run saves a report and certificate in your
            organization.
          </p>
          <div className="actions">
            {busy ? (
              <>
                <span role="status">Waiting for the analysis service…</span>
                <button onClick={cancel}>Cancel</button>
              </>
            ) : (
              <>
                <button className="primary" onClick={() => run(selection)}>
                  Analyze
                </button>
                <button onClick={() => setSelection(undefined)}>Edit selection</button>
              </>
            )}
          </div>
        </>
      )}
    </section>
  );
}
