import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { comparisonSources, ruleEvidence } from "../lib/annual.mjs";

const sample = (slug) =>
  JSON.parse(
    readFileSync(
      new URL("../public/examples/" + slug + ".json", import.meta.url),
    ),
  );
const apple = sample("apple");
const depot = sample("home-depot");

test("every indicator in both saved reports has matching source amounts", () => {
  for (const report of [apple, depot]) {
    for (const [label, , prior] of report.overview) {
      const key = label.toLowerCase().replaceAll(" ", "_");
      const sources = comparisonSources(report, key, prior !== "—");
      assert.ok(
        sources.some((v) => v.end === report.filing.period),
        key,
      );
      if (prior !== "—")
        assert.ok(
          sources.some((v) => v.end === report.filing.previous.period),
          key,
        );
      assert.equal(new Set(sources).size, sources.length);
    }
  }
});

test("debt traces include commercial paper once and exclude duplicate maturities", () => {
  for (const report of [apple, depot]) {
    const sources = comparisonSources(report, "total_debt", report === apple);
    const current = sources.filter((v) => v.end === report.filing.period);
    assert.equal(current.length, 2);
    assert.equal(
      current.reduce((sum, v) => sum + v.amount, 0),
      report.inputs.current.total_debt,
    );
    if (report === depot) assert.equal(sources.length, 2);
  }
});

test("a prior closing balance contributes to days but prior sales do not", () => {
  const refs = comparisonSources(apple, "receivable_days", false);
  assert.deepEqual(
    refs.filter((v) => v.end !== apple.filing.period).map((v) => v.item),
    ["accounts_receivable"],
  );
  const cash = comparisonSources(apple, "operating_cash_flow", true);
  assert.deepEqual(
    cash.map((v) => v.amount / 1e6),
    [145097, 111482],
  );
});

test("current gateway names resolve both borrowings and split debt", () => {
  const current = {
    borrowings: 5,
    short_term_debt: 5,
    current_maturities: 3,
    long_term_debt: 7,
    term_debt: 10,
    total_debt: 15,
  };
  const example = {
    synthetic: true,
    inputs: { current },
    assessment: { metrics: {} },
    filing: {
      period: "2025",
      facts: ["borrowings", "current_maturities", "long_term_debt"].map(
        (item) => ({
          item,
          amount: current[item],
          end: "2025",
        }),
      ),
    },
  };
  const sources = comparisonSources(example, "total_debt", false);
  assert.equal(
    sources.reduce((sum, v) => sum + v.amount, 0),
    15,
  );
});

test("published priorities match the order displayed in the report", () => {
  assert.deepEqual(
    depot.brief.priorities.map((r) => r.id),
    ["SOL_001", "LIQ_003"],
  );
  assert.equal(
    ruleEvidence(["current_ratio=1.0231998352117235 < 1.25"]),
    "current ratio = 1.023 < 1.25",
  );
});

test("rounded values stay on the observed side of each rule threshold", () => {
  assert.equal(
    ruleEvidence(["current_ratio=1.249999 < 1.25"]),
    "current ratio = 1.249999 < 1.25",
  );
  assert.equal(
    ruleEvidence(["net_margin=-0.1000001 < -0.1"]),
    "net margin = -0.1000001 < -0.1",
  );
  assert.equal(ruleEvidence(["cash=1.2e-8 > 0"]), "cash = 1.2e-8 > 0");
  assert.equal(
    ruleEvidence(["material_weakness=True == True"]),
    "material weakness=True == True",
  );
});

test("suggestions prefer tickers, CIK and Chinese aliases without modifying the index", async () => {
  const { matches } = await import("../lib/annual.mjs");
  const index = {
    aliases: { 苹果: "AAPL" },
    companies: [
      ["APLE", "Apple Hospitality", "0000000002"],
      ["AAPL", "Apple Inc.", "0000320193"],
      ["AAPLX", "Example", "0000000003"],
    ],
  };
  for (const q of ["苹果", " aapl ", "320193"])
    assert.equal(matches(index, q)[0][0], "AAPL");
  assert.equal(matches(index, "apple").length, 2);
  assert.deepEqual(matches(index, "   "), []);
  assert.equal(index.companies[0][0], "APLE");
});

test("saved priorities map to expandable source rows and readable filenames", async () => {
  const { reportName, basisKey } = await import("../lib/annual.mjs");
  for (const report of [apple, depot]) {
    const names = report.overview.map(([name]) =>
      name.toLowerCase().replaceAll(" ", "_"),
    );
    for (const q of report.brief.priorities) {
      for (const k of q.keys) {
        assert.ok(names.includes(basisKey(k)));
        assert.ok(comparisonSources(report, basisKey(k), false).length >= 2);
      }
    }
  }
  assert.equal(
    reportName(depot, "certificate", "home-depot"),
    `HD_10-K_2026-02-01_${depot.certificate.bundle_id.slice(7, 15)}.certificate.json`,
  );
  assert.equal(basisKey("net_income_growth"), "net_income");
  assert.equal(basisKey("operating_margin_change"), "operating_margin");
});

test("additional ratio, cash and equity rows keep the right periods", () => {
  const keys = (k, compare = false) =>
    comparisonSources(apple, k, compare).map((x) => x.item);
  assert.deepEqual(keys("quick_ratio").sort(), [
    "current_assets",
    "current_liabilities",
    "inventory",
  ]);
  assert.equal(keys("cash", true).length, 2);
  assert.equal(keys("roa").filter((key) => key === "total_assets").length, 2);
  assert.ok(keys("cash_conversion_cycle", true).includes("accounts_payable"));
});

test("ratio substitutions use stored operands and never evaluate a formula", async () => {
  const { ratioExample, rowKey } = await import("../lib/annual.mjs");
  const { metrics } = depot.assessment;
  assert.deepEqual(ratioExample(metrics.debt_to_equity), {
    numbers: "53,861 ÷ 12,813",
    millions: true,
    value: "4.204",
  });
  assert.equal(
    ratioExample(metrics.quick_ratio).numbers,
    "(34,391 - 25,817) ÷ 32,424",
  );
  assert.equal(ratioExample(metrics.interest_coverage), null);
  assert.equal(ratioExample(metrics.receivable_days), null);
  assert.equal(
    ratioExample({ ...metrics.current_ratio, formula: "custom(a) / b" }),
    null,
  );
  assert.equal(rowKey("inventory_days_change"), "inventory_days_change");
  assert.equal(rowKey("net_income_growth"), "net_income");
});

test("liquidity haircut is reversible and cannot cross an undefined denominator", async () => {
  const { liquidityStress } = await import("../lib/annual.mjs");
  assert.deepEqual(liquidityStress(200, 100, 50), {
    ratio: 1,
    balance: 0,
    boundary: 50,
  });
  assert.equal(liquidityStress(100, 150, 10).boundary, null);
  for (const args of [
    [100, 0, 5],
    [null, 20, 0],
    [10, -1, 0],
    [30, 20, 101],
  ]) {
    assert.equal(liquidityStress(...args), null);
  }
  const { current_assets: a, current_liabilities: l } = apple.inputs.current;
  assert.equal(liquidityStress(a, l, 0).balance, 3942e6);
  assert.ok(liquidityStress(a, l, 5).balance < 0);
});

test("near-threshold numbers never round across the decision boundary", async () => {
  const { screenNumber } = await import("../lib/annual.mjs");
  const q = apple.brief.checks.find((x) => x.metric === "current_ratio");
  assert.equal(q.status, "alert");
  assert.equal(screenNumber(q, 1.249999), "1.249999×");
  assert.equal(screenNumber(q, null), "—");
  const open = depot.brief.checks.find((x) => x.metric === "free_cash_flow");
  assert.equal(open.status, "open");
  assert.equal(open.value, null);
  assert.equal(open.if_above, "capital_expenditure");
  assert.equal(open.crossing_usd, 16_325_000_000);
});

test("bank evidence spans both annual columns and keeps percentage-point units", async () => {
  const { screenNumber } = await import("../lib/annual.mjs");
  const jpm = sample("jpmorgan");
  for (const q of jpm.brief.checks) {
    const facts = comparisonSources(jpm, q.metric, false);
    assert.equal(
      facts.length,
      Object.keys(jpm.assessment.metrics[q.metric].inputs).length,
    );
    assert.ok(facts.every((f) => f.context && f.url === jpm.filing.url));
    assert.ok(
      screenNumber(q, q.value).endsWith(
        q.metric.endsWith("_delta") ? " pp" : "%",
      ),
    );
  }
  const prior = jpm.filing.facts.find(
    (f) => f.item === "deposits" && f.end === jpm.filing.previous.period,
  );
  prior.amount++;
  assert.equal(comparisonSources(jpm, "bank_deposit_yoy", false).length, 1);
});

test("bounds round outwards", async () => {
  const { screenNumber } = await import("../lib/annual.mjs");
  const q = sample("microsoft").brief.checks.find((x) => x.rule === "SOL_002");
  assert.equal(screenNumber(q, q.value), "27.58%");
  assert.equal(screenNumber({ ...q, basis: "lower" }, 0.673499), "67.34%");
});
