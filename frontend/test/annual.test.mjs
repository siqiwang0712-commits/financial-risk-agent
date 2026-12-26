import test from "node:test";
import assert from "node:assert/strict";
import { readAnnual } from "../lib/annual.mjs";

const encode = (x) => Buffer.from(JSON.stringify(x)).toString("base64");
const cert = { bundle_id: "abc", certificate_hash: "123" };
const files = {
  pdf: btoa("%PDF-1.4"),
  csv: btoa("value"),
  json: encode({ id: "abc", company: "Café", certificate: cert }),
  certificate: encode(cert),
};
function body(text, width = 7) {
  const data = new TextEncoder().encode(text);
  return new ReadableStream({
    start(controller) {
      for (let i = 0; i < data.length; i += width)
        controller.enqueue(data.slice(i, i + width));
      controller.close();
    },
  });
}
test("multi-byte status and four matching downloads survive arbitrary framing", async () => {
  for (const width of [1, 13, 1000]) {
    const stages = [];
    const result = await readAnnual(
      body('{"stage":"核验"}\n' + JSON.stringify({ files }) + "\n", width),
      (s) => stages.push(s),
    );
    assert.deepEqual(stages, ["核验"]);
    assert.equal(result.report.company, "Café");
    assert.deepEqual(result.files, files);
  }
});
test("incomplete or unrelated files never fall back to an example", async () => {
  for (const change of [
    { csv: "" },
    { pdf: "AA==" },
    { certificate: encode({ ...cert, bundle_id: "xyz" }) },
  ]) {
    await assert.rejects(
      readAnnual(
        body(JSON.stringify({ files: { ...files, ...change } }) + "\n"),
        () => {},
      ),
    );
  }
  await assert.rejects(readAnnual(body('{"files":'), () => {}));
  assert.deepEqual(
    await readAnnual(body('{"error":"Unavailable"}\n'), () => {}),
    { error: "Unavailable" },
  );
});

test("full queues keep unknown labels and the same paired denominator", async () => {
  const { readFileSync } = await import("node:fs");
  const data = JSON.parse(readFileSync(new URL("../lib/selection.json", import.meta.url)));
  for (const model of [data.margin, data.linear]) {
    assert.equal(model.bands.reduce((n, b) => n + b.n, 0), data.all.n);
    model.queues.forEach((q, i) => {
      assert.equal(q.n, data.paired[i].k);
      assert.equal(q.unknown, q.insufficient + q.ambiguous);
      assert.equal(q.n, q.events + q.non_events + q.unknown);
    });
  }
  assert.equal(data.margin.queues.at(-1).unknown, 149);
});

test("saved reports distinguish proposal ablations from authorized decisions", async () => {
  const { readFileSync } = await import("node:fs");
  for (const slug of ["apple", "microsoft", "home-depot", "jpmorgan"]) {
    const { assessment: a } = JSON.parse(readFileSync(new URL(
      "../public/examples/" + slug + ".json", import.meta.url,
    )));
    const report = a.final_sensitivity;
    assert.equal(report.baseline, a.final_decision);
    assert.equal(report.completed + report.not_evaluated, report.eligible);
    assert.equal(report.changes, report.trials.filter((x) => x.final_decision !== a.final_decision).length);
    assert.ok(a.assurance.evidence_fragility.ablations.every((x) =>
      x.scope === "PROPOSAL_ONLY" && x.final_decision_impact === null));
  }
});
