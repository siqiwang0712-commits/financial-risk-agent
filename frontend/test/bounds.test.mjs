import test from "node:test";
import assert from "node:assert/strict";
import { bound } from "../lib/bounds.mjs";
test("one-sided limits and Bonferroni", () => {
  assert.equal(bound(0, 0, 0.05), null);
  assert.equal(bound(5, 5, 0.05), 1);
  assert.ok(Math.abs(bound(10, 1, 0.05) - 0.3941633024365047) < 1e-12);
  assert.ok(bound(59, 0, 0.05) < 0.05 && bound(58, 0, 0.05) > 0.05);
  assert.ok(bound(59, 0, 0.005) > 0.05);
  assert.throws(() => bound(0, 1, 0.05));
});
