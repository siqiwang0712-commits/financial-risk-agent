import Link from "next/link";
import { PageIntro } from "../../components/PageIntro";
import { pageInfo, source } from "../../lib/project";
import experimentsData from "../../lib/records/experiments.json";
const { development, grid } = experimentsData;
import researchData from "../../lib/research.json";
const { p, n, bars } = researchData;
export const metadata = pageInfo(
  "/research",
  "The paired cost proof, data-driven acquisition results and the limits of the historical E4 ranking study.",
);
const rows = development.results;
const methods = [...new Set(rows.map((r) => r.method))];
const names = [
  "Static information per fee",
  "Nominal adaptive",
  "Restricted robust",
  "RACE",
  "Hindsight reference",
];
const pct = (n: number | null) => (n === null ? "Undefined" : (n * 100).toFixed(2) + "%");
export default function Research() {
  return (
    <div className="wrap content">
      <PageIntro label="Research" title="Decisions under unknown dependence">
        Knowing how often each source fails leaves a second question open. How often will the
        sources fail together?
      </PageIntro>
      <nav className="crosslinks" aria-label="Research contents">
        <a href="#theory">Paired model</a>
        <a href="#race">RACE results</a>
        <a href="#e4">Historical E4</a>
        <a href="#replication">Reproduction</a>
        <a href="#tools">Interactive tools</a>
      </nav>
      <section className="spread" id="theory">
        <div>
          <div className="eyebrow">Theory</div>
          <h2>One policy for every overlap</h2>
          <a href={source + "research/robust/THEORY.md"}>Read the proof</a>
        </div>
        <div>
          <p className="lead">
            At 70% coverage, every law in the example admits a policy. No single policy works for
            the whole interval.
          </p>
          <p>
            Each reading has a 20% error rate. Joint error ranges from 0% to 4%, and the allowed
            error among issued decisions is 10%. At the lower endpoint the readings agree less
            often. At the upper endpoint agreements carry more risk.
          </p>
          <p>
            At positive, finite costs in the tight-risk paired model, the price of using one policy
            obeys a sharp bound. Here ε denotes the conditional error limit.
          </p>
          <pre>C(robust) / max C(known) ≤ 1 / (1 − 2ε)</pre>
          <p>
            Two linear programs and the analytic solution agreed on{" "}
            {grid.feasible + grid.infeasible} settings, including {grid.infeasible} infeasible
            targets. The proof applies within this model.{" "}
            <a href={source + "research/novelty/NOVELTY_AUDIT.md"}>Priority remains open</a>.
          </p>
          <Link href="/lab?v=20,0,4,10,70,1,2,3">Try the 70% counterexample →</Link>
        </div>
      </section>
      <section id="race">
        <div className="eyebrow">Development experiment</div>
        <h2>RACE did not outperform nominal planning</h2>
        <p>
          RACE uses one query policy across an empirical distribution and 12 bootstrap samples. We
          fitted the planner on {development.train} historical rows and checked it on{" "}
          {development.exposed_test} other rows. The underlying models had already been developed on
          these companies.
        </p>
        <div className="scroll" tabIndex={0} role="region" aria-label="Planner comparison">
          <table>
            <caption>Nine combinations of risk limit and budget per method</caption>
            <thead>
              <tr>
                <th>Method</th>
                <th>Met both limits¹</th>
                <th>Mean coverage</th>
                <th>Zero coverage</th>
              </tr>
            </thead>
            <tbody>
              {methods.map((m, i) => {
                const sub = rows.filter((r) => r.method === m);
                return (
                  <tr key={m}>
                    <th>{names[i]}</th>
                    <td>
                      {sub.filter((r) => r.valid).length} / {sub.length}
                    </td>
                    <td>{pct(sub.reduce((sum, r) => sum + r.coverage, 0) / sub.length)}</td>
                    <td>{sub.filter((r) => !r.coverage).length}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="note">
          ¹ A pass requires positive coverage as well as compliance with the fee and risk limits.
          Hindsight uses the probe labels when planning. It is an upper reference only.
        </p>
        <p>
          At the 10% limit, RACE issued relatively few decisions and still incurred over 20%
          conditional error at every budget. Resampling the fitted table did not protect these rare
          cases. The values below are operating points on fixed data, without population confidence
          intervals.
        </p>
        <details>
          <summary>All {rows.length} operating points</summary>
          <div role="region" aria-label="Full development results" className="scroll" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  {["Method", "Limit", "Budget", "Coverage", "Error", "Fee", "Passed"].map((v) => (
                    <th key={v}>{v}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.method + r.epsilon + "/" + r.budget}>
                    <th>{names[methods.indexOf(r.method)]}</th>
                    <td>{r.epsilon * 100}%</td>
                    <td>{r.budget}</td>
                    <td>{pct(r.coverage)}</td>
                    <td>{pct(r.risk)}</td>
                    <td>{r.cost.toFixed(3)}</td>
                    <td>{r.valid ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
        <div className="crosslinks">
          <a href={source + "research/robust/results.json"}>Source data</a>
          <a href={source + "research/robust/frontier.svg"}>Vector figure</a>
          <Link href="/lab?tool=coverage">Compare known-table strategies</Link>
        </div>
      </section>
      <section id="e4" className="spread">
        <div>
          <div className="eyebrow">Historical study · v0.3.4</div>
          <h2>E4 measured ranking</h2>
        </div>
        <div>
          <p>
            Of {n.toLocaleString("en-US")} companies in E4, {p.n_pairs} had outcomes that met the
            verification criteria. Adding temporal information changed AUROC from{" "}
            {bars[0].toFixed(3)} (B0) to {bars[1].toFixed(3)} (B6) on that subset.
          </p>
          <dl className="ledger">
            <div>
              <dt>Paired difference · {p.hypothesis}</dt>
              <dd>+{p.observed_delta.toFixed(3)}</dd>
            </div>
            <div>
              <dt>95% interval</dt>
              <dd>
                +{p.ci_low.toFixed(3)} to +{p.ci_high.toFixed(3)}
              </dd>
            </div>
            <div>
              <dt>Holm-adjusted p</dt>
              <dd>{p.holm_adjusted_p.toFixed(4)}</dd>
            </div>
          </dl>
          <p>
            The separate E4-S audit used 675 observations. E4-R examined robustness after the
            initial study. None of these studies estimates the error rate of decisions issued by
            RACE.
          </p>
          <div className="crosslinks">
            <a href={source + "research/e4/public/VALIDATION_REPORT.md"}>E4 report</a>
            <a href={source + "research/e4_statistical_audit/AUDIT_REPORT.md"}>E4-S audit</a>
            <a href={source + "research/e4r_automated_robustness/README.md"}>E4-R analyses</a>
          </div>
        </div>
      </section>
      <section id="tools">
        <h2>Interactive tools</h2>
        <nav className="crosslinks" aria-label="Interactive tools">
          <Link href="/lab">Research lab</Link>
          <Link href="/benchmark">FinRiskBench</Link>
          <Link href="/filings">Filing audit</Link>
          <Link href="/certificates">Certificate explorer</Link>
        </nav>
      </section>
      <section id="replication">
        <h2>Reproduce the results</h2>
        <p>
          Use the <Link href="/developers">research checkout</Link>. The first command checks
          historical artifacts. The second regenerates the development results locally.
        </p>
        <pre>python -m research.v050.core --check{"\n"}python -m research.robust.run</pre>
        <a href={source + "FINAL_ROBUST_ASSURANCE_REPORT.md"}>Methods and limitations</a>
      </section>
    </div>
  );
}
