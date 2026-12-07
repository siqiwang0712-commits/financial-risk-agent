import { PageIntro } from "../../components/PageIntro";
import { Repair } from "../../components/Repair";
import researchData from "../../lib/research.json";
const { bench } = researchData;
import coreData from "../../lib/core.json";
const { cases, filings, firms, tasks } = coreData;
import { pageInfo, source } from "../../lib/project";
export const metadata = pageInfo(
  "/benchmark",
  "Try a budgeted evidence repair task and inspect public FinRiskBench protocols and baseline results.",
);
const ford = cases.find((c) => c.id === "f-2023")!.fields;
const labels = {
  dependency: "Shared source",
  repair: "Evidence repair",
  budget: "Budgeted decision",
  authorization: "Selective authorization",
};
export default function Page() {
  return (
    <div className="wrap content">
      <PageIntro label="Public development set" title="FinRiskBench">
        A correct amount can still refer to the wrong period, unit or accounting scope. The
        benchmark checks both the answer and the evidence cited for it.
      </PageIntro>
      <section>
        <Repair assets={ford.current_assets} liabilities={ford.current_liabilities} />
      </section>
      <section>
        <h2>Interactive tasks · 2.0 preview</h2>
        <p>
          Each variant reuses the same 87 filings. A rule-based agent must distinguish duplicate
          sources, repair an altered unit, respect a query limit or withhold when a fact is missing.
        </p>
        <div className="scroll" role="region" aria-label="Interactive baseline" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Challenge</th>
                <th>Issued</th>
                <th>Reads</th>
                <th>Wrong</th>
                <th>Unsupported</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(bench).map(([name, r]) => (
                <tr key={name}>
                  <th>{labels[name as keyof typeof labels]}</th>
                  <td>
                    {r.issued} / {r.n}
                  </td>
                  <td>{r.cost}</td>
                  <td>{r.wrong}</td>
                  <td>{r.unsupported}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">
          These are deterministic checks against published machine references. Zero observed errors
          here cannot establish a population guarantee.
        </p>
        <a href={source + "research/finriskbench/interactive.py"}>Agent protocol and scorer</a>
      </section>
      <section className="spread">
        <h2>Extraction and stale evidence</h2>
        <div>
          <p>
            The historical extraction set has {tasks.toLocaleString("en-US")} tasks from {filings}{" "}
            filings by {firms} companies. One lookup disagreed with the requested accounting scope.
            Ford’s consolidated profit and profit attributable to Ford differ.
          </p>
          <p>
            A separate diagnostic plants stale values or accessions in 770 year pairs. An
            accession-only check missed all 770 stale amounts among 2,310 judgments.
          </p>
          <p>
            The sets are public and share source material. No independent human labels have been
            added.
          </p>
          <pre>python -m research.finriskbench.interactive</pre>
          <a href={source + "research/finriskbench/README.md"}>
            Dataset card and evaluation commands
          </a>
        </div>
      </section>
    </div>
  );
}
