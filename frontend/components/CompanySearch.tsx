"use client";
import { useState, useEffect } from "react";
import { matches, type Directory } from "../lib/annual.mjs";
import { useLanguage } from "./Language";

export function CompanySearch({
  busy,
  run,
  ready,
}: {
  busy: boolean;
  run: (company: string) => void;
  ready: boolean;
}) {
  const { t } = useLanguage();
  const [query, setQuery] = useState(""),
    [directory, setDirectory] = useState<Directory>(),
    [focused, setFocused] = useState(false),
    [cursor, setCursor] = useState(-1);
  const options = focused && directory ? matches(directory, query) : [];
  useEffect(() => {
    if (!ready || !focused || directory) return;
    const ctl = new AbortController();
    fetch("/api/online?directory=1", { signal: ctl.signal })
      .then((res) => (res.ok ? res.json() : null))
      .then((d) => {
        if (!ctl.signal.aborted && Array.isArray(d?.companies)) setDirectory(d);
      })
      .catch(() => {}); // Exact queries still work without autocomplete.
    return () => ctl.abort();
  }, [ready, focused, directory]);
  function choose(id: string) {
    setQuery(id);
    setFocused(false);
    setCursor(-1);
    run(id);
  }
  return (
    <form
      autoComplete="off"
      className="lookup"
      onSubmit={(e) => {
        e.preventDefault();
        if (!busy && ready) choose(options[cursor]?.[0] || query.trim());
      }}
    >
      <div className="picker">
        <input
          name="company"
          value={query}
          type="search"
          aria-label={t(
            "公司名称、股票代码或 CIK",
            "Company name, ticker or CIK",
          )}
          role="combobox"
          aria-autocomplete="list"
          aria-controls="companies"
          aria-expanded={!!options.length}
          aria-activedescendant={
            options[cursor] ? "company-" + cursor : undefined
          }
          onChange={(e) => {
            setQuery(e.target.value);
            setFocused(true);
            setCursor(-1);
          }}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              setFocused(false);
              setCursor(-1);
            }
            if (
              (e.key === "ArrowDown" || e.key === "ArrowUp") &&
              options.length
            ) {
              e.preventDefault();
              setCursor(
                ((cursor < 0 && e.key === "ArrowUp" ? 0 : cursor) +
                  (e.key === "ArrowDown" ? 1 : -1) +
                  options.length) %
                  options.length,
              );
            }
          }}
          onBlur={() => {
            setFocused(false);
            setCursor(-1);
          }}
          onFocus={() => setFocused(true)}
          disabled={busy}
          required
          maxLength={100}
          placeholder={t(
            "公司名或代码，如 苹果、AAPL",
            "Company name or ticker, e.g. AAPL",
          )}
        />
        <ul id="companies" role="listbox" hidden={!options.length}>
          {options.map(([ticker, title, cik], i) => (
            <li
              role="option"
              aria-selected={cursor === i}
              key={ticker + cik}
              id={"company-" + i}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => choose(ticker)}
            >
              <b>{ticker}</b> {title} <small>CIK {cik}</small>
            </li>
          ))}
        </ul>
      </div>
      <button
        className="primary"
        disabled={busy || !ready || (!!query && !query.trim())}
      >
        {t("查看年报", "View report")} <span aria-hidden="true">→</span>
      </button>
    </form>
  );
}
