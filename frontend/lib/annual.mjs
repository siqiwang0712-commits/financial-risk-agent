// The final NDJSON frame can span many chunks. Join it once, after the newline.
export async function readAnnual(stream, onStage) {
  if (!stream) throw new Error("Missing response body");
  const reader = stream.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let parts = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) throw new Error("Incomplete review");
      size += value.byteLength;
      if (size > 4_100_000) throw new Error("Review exceeds stream limit");
      const lines = decoder.decode(value, { stream: true }).split("\n");
      const last = lines.pop();
      for (const line of lines) {
        parts.push(line);
        const frame = JSON.parse(parts.join(""));
        parts = [];
        if (typeof frame.error === "string") return { error: frame.error };
        if (typeof frame.stage === "string") {
          onStage(frame.stage);
          continue;
        }
        const { files } = frame;
        for (const name of ["pdf", "csv", "json", "certificate"]) {
          if (typeof files?.[name] !== "string" || !files[name])
            throw new Error("Missing download");
        }
        const parse = (s) =>
          JSON.parse(
            new TextDecoder("utf-8", { fatal: true }).decode(bytes(s)),
          );
        const report = parse(files.json);
        const certificate = parse(files.certificate);
        if (
          !report.id ||
          report.id !== certificate.bundle_id ||
          !certificate.certificate_hash ||
          report.certificate?.certificate_hash !==
            certificate.certificate_hash ||
          !files.pdf.startsWith("JVBERi0")
        )
          throw new Error("Mismatched report");
        return { report, files };
      }
      if (last) parts.push(last);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

export function bytes(s) {
  const binary = atob(s);
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; ++i) out[i] = binary.charCodeAt(i);
  return out;
}

export function ruleEvidence(items) {
  // A value just below 1.25 must never read "1.25 < 1.25" after rounding.
  const comparison =
    /=(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)\s+([<>]=?|==)\s+(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)/gi;
  return items
    .map((item) =>
      item.replaceAll("_", " ").replace(comparison, (_, raw, op, limit) => {
        const value = Number(raw);
        const rounded = Number(value.toPrecision(4));
        const boundary = Number(limit);
        const display =
          Math.sign(value - boundary) === Math.sign(rounded - boundary)
            ? rounded.toString()
            : raw;
        return " = " + display + " " + op + " " + limit;
      }),
    )
    .join(" · ");
}

// Resolve the reported amounts behind a comparison without recomputing
// the metric or changing a saved report. The original saved filings label
// LongTermDebt as total_debt and LongTermDebtCurrent as short_term_debt.
export function comparisonSources(report, key, compare) {
  const { filing, inputs, assessment } = report;
  const periods = [[filing.period, inputs.current]];
  if (filing.previous && inputs.previous)
    periods.push([filing.previous.period, inputs.previous]);

  const metric = assessment.metrics[key];
  if (key.startsWith("bank_") && metric)
    return filing.facts.filter((fact) => {
      if (!fact.context || fact.unit !== "USD" || fact.url !== filing.url)
        return false;
      const prefix =
        fact.end === filing.period
          ? ""
          : fact.end === filing.previous?.period
            ? "prior_"
            : null;
      return (
        prefix != null && metric.inputs[prefix + fact.item] === fact.amount
      );
    });
  const basis = {
    receivables_basis: "accounts_receivable",
    inventory_basis: "inventory",
    payables_basis: "accounts_payable",
    equity_basis: "shareholder_equity",
    assets_basis: "total_assets",
  };
  const fields = Object.keys(metric?.inputs ?? { [key]: true });
  const sources = new Set();
  for (const [index, [period, values]] of periods.entries()) {
    const facts = filing.facts.filter((fact) => fact.end === period);
    function collect(name) {
      if (
        key === "cash_conversion_cycle" &&
        ["receivable_days", "inventory_days", "payable_days"].includes(name)
      ) {
        for (const fact of comparisonSources(report, name, compare))
          sources.add(fact);
        return;
      }
      if (name === "EBIT")
        return collect(values.ebit != null ? "ebit" : "operating_income");
      if (name === "EBITDA") return collect("ebitda");
      if (name === "free_cash_flow") {
        collect("operating_cash_flow");
        collect("capital_expenditure");
        return;
      }
      if (values[name] == null) return;
      const match = facts.find(
        (fact) =>
          fact.item === name &&
          fact.amount === values[name] &&
          !(
            name === "short_term_debt" &&
            fact.concept.endsWith(":LongTermDebtCurrent")
          ),
      );
      if (name === "total_debt") {
        collect("term_debt");
        collect("short_term_debt");
      } else if (match) {
        sources.add(match);
      } else if (name === "term_debt") {
        const term = facts.find(
          (fact) =>
            fact.item === "total_debt" &&
            fact.amount === values.term_debt &&
            /:LongTermDebt(AndFinanceLeaseObligations)?$/.test(fact.concept),
        );
        if (term) sources.add(term);
        else {
          collect("current_maturities");
          collect("long_term_debt");
        }
      } else if (name === "short_term_debt") {
        collect(values.borrowings != null ? "borrowings" : "commercial_paper");
      } else if (name === "gross_profit") {
        collect("revenue");
        collect("cost_of_revenue");
      }
    }
    for (const name of fields) {
      // Turnover days have no prior comparison. Only the opening balance
      // contributes, and only if that balance actually exists.
      if (index && !compare && !basis[name]) continue;
      if (name === "COGS") {
        collect("revenue");
        collect("gross_profit");
      } else {
        collect(basis[name] ?? name);
      }
    }
  }
  return [...sources];
}

// Filter the public directory locally. Keystrokes stay on the device.
export function matches(index, query) {
  const text = query.trim().toLowerCase();
  if (!text) return [];
  const key = (
    Object.hasOwn(index.aliases, text) ? index.aliases[text] : text
  ).toLowerCase();
  const top = [],
    rest = [];
  for (const company of index.companies) {
    const [ticker, title, cik] = company,
      id = ticker.toLowerCase();
    if (id === key || (/^\d{1,10}$/.test(key) && cik === key.padStart(10, "0")))
      top.unshift(company);
    else if (id.startsWith(key)) top.push(company);
    else if (key.length >= 2 && title.toLowerCase().includes(key))
      rest.push(company);
  }
  return top.concat(rest).slice(0, 6);
}

export function reportName(report, kind, sample) {
  const { filing: f } = report;
  const label = (
    sample === "apple"
      ? "AAPL"
      : sample === "home-depot"
        ? "HD"
        : f.ticker || report.assessment.company
  )
    .replace(/[^a-zA-Z0-9.-]+/g, "-")
    .slice(0, 48);
  const ext = kind === "certificate" ? "certificate.json" : kind;
  return (
    [
      label,
      f.form.replace("/", "-"),
      f.period,
      report.id.replace(/^bundle_/, "").slice(0, 8),
    ].join("_") +
    "." +
    ext
  );
}

export function basisKey(key) {
  return key.replace(/_(growth|change)$/, "");
}

// Display a substitution using the frozen inputs and result, without evaluating formula text.
export function ratioExample(metric) {
  if (!Number.isFinite(metric?.value)) return null;
  const { inputs, formula, value } = metric;
  if (!/^(?:[a-z_]+|\(current_assets - inventory\)) \/ [a-z_]+$/.test(formula))
    return null;
  const fields = formula.match(/[a-z_]+/g);
  if (fields.some((k) => !Number.isFinite(inputs[k]))) return null;
  const millions = fields.every(
    (k) => !inputs[k] || Math.abs(inputs[k]) >= 1000,
  );
  const numbers = formula
    .replace(/[a-z_]+/g, (k) =>
      (inputs[k] / (millions ? 1e6 : 1)).toLocaleString("en-US", {
        maximumFractionDigits: 6,
      }),
    )
    .replace(" / ", " ÷ ");
  return { numbers, millions, value: Number(value.toPrecision(4)).toString() };
}

export function rowKey(k) {
  return k.endsWith("_days_change") || k.endsWith("_cycle_change")
    ? k
    : basisKey(k);
}

// A one-variable sensitivity calculation. Never mutates a filing or its decision.
export function liquidityStress(assets, liabilities, haircut) {
  if (
    ![assets, liabilities, haircut].every(Number.isFinite) ||
    assets < 0 ||
    liabilities <= 0 ||
    haircut < 0 ||
    haircut > 100
  )
    return null;
  const remaining = assets * ((100 - haircut) / 100);
  const ratio = remaining / liabilities;
  if (!Number.isFinite(ratio)) return null;
  return {
    ratio,
    balance: remaining - liabilities,
    boundary:
      assets > 0 && assets >= liabilities
        ? 100 * ((assets - liabilities) / assets)
        : null,
  };
}

export function screenNumber(check, value) {
  if (value == null) return "—";
  const percent =
    check.metric.startsWith("bank_") ||
    ["operating_margin", "debt_to_assets"].includes(check.metric);
  const money = check.metric === "free_cash_flow";
  const scale = percent ? 100 : money ? 1e-6 : 1;
  const n = value * scale;
  const limit = check.threshold * scale;
  // Never round a bound towards the interior of the feasible interval.
  const rounded =
    check.basis === "upper"
      ? Math.ceil(n * 100) / 100
      : check.basis === "lower"
        ? Math.floor(n * 100) / 100
        : Number(n.toFixed(2));
  // A display must never put an amount on the wrong side of a strict threshold.
  const shown =
    Math.sign(n - limit) === Math.sign(rounded - limit)
      ? rounded.toLocaleString("en-US", { maximumFractionDigits: 2 })
      : String(n);
  return (
    shown +
    (check.metric.endsWith("_delta")
      ? " pp"
      : percent
        ? "%"
        : money
          ? " M"
          : "×")
  );
}
