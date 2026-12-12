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

// Order follow-up questions by rule weight, with one per category. This
// presentation order never changes the engine's score or decision.
export function reviewPriorities(rules) {
  const selected = new Map();
  for (const rule of [...rules].sort((a, b) => b.score_delta - a.score_delta)) {
    if (!selected.has(rule.category)) selected.set(rule.category, rule);
    if (selected.size === 2) break;
  }
  return [...selected.values()];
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
  const basis = {
    receivables_basis: "accounts_receivable",
    inventory_basis: "inventory",
  };
  const fields = Object.keys(metric?.inputs ?? { [key]: true });
  const sources = new Set();
  for (const [index, [period, values]] of periods.entries()) {
    const facts = filing.facts.filter((fact) => fact.end === period);
    function collect(name) {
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
