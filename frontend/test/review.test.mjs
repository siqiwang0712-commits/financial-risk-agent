import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  comparisonSources,
  reviewPriorities,
  ruleEvidence,
} from "../lib/annual.mjs";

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

test("priorities span categories without mutating reported rule order", () => {
  const rules = depot.assessment.triggered_rules;
  const original = structuredClone(rules);
  assert.deepEqual(
    reviewPriorities(rules).map((r) => r.rule_id),
    ["SOL_001", "LIQ_003"],
  );
  assert.deepEqual(rules, original);
  assert.deepEqual(reviewPriorities([]), []);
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
