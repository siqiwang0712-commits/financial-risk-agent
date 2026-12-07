import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { decode, experiment, presets } from "../lib/experiments.mjs";

test("Shared configurations cannot bypass slider constraints", () => {
  for (const v of Object.values(presets)) assert.deepEqual(decode(v.join()), v);
  for (const s of [
    "20,0,4,10,50,0,2,1",
    "20,0,25,10,50,1,2,2",
    "1,2",
    "20,,4,10,50,1,2,2",
    "20,0,4,10,NaN,1,2,2",
    "20,0,4,10,50,1,2,1.555",
  ])
    assert.deepEqual(decode(s), presets.interval);
});
test("The displayed example, separation and zero-coverage boundary", () => {
  const { known, robust, premium } = experiment(presets.interval);
  assert.ok(Math.abs(known.cost - 41 / 24) < 1e-12 && Math.abs(robust.cost - 41 / 22) < 1e-12);
  assert.ok(Math.abs(premium - 1 / 11) < 1e-12);
  const gap = experiment(presets.separation);
  assert.equal(gap.robust.cost, null);
  assert.ok(gap.known.cost > 0);
  assert.equal(experiment([20, 0, 4, 10, 0, 1, 2, 0]).premium, null);
});
test("Published records and Guardian match repository sources byte for byte", () => {
  const read = (p) => readFileSync(new URL(p, import.meta.url));
  for (const id of ["aapl-2021", "msft-2022", "f-2023"])
    assert.deepEqual(
      read("../lib/records/" + id + ".json"),
      read("../../research/v050/cases/" + id + ".json"),
    );
  assert.deepEqual(
    read("../lib/records/experiments.json"),
    read("../../research/robust/results.json"),
  );
  for (const path of ["../components/guardian.png", "../app/icon.png"])
    assert.deepEqual(read(path), read("../../docs/assets/finrisk-guardian-logo.png"));
});
