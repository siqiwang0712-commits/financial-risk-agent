import Link from "next/link";
import { LegacyLinks } from "../components/LegacyLinks";
import { Frontier, Legend } from "../components/Frontier";
import { paired } from "../lib/paired.mjs";
import { source } from "../lib/project";

const known = paired(20, 4, 4, 10, 50, 1, 2, 2);
const robust = paired(20, 0, 4, 10, 50, 1, 2, 2);
const index = [
  [
    "/filings",
    "Filing audit",
    "Compare Apple’s reported balance sheet date with the date in the SEC data cache.",
  ],
  [
    "/workbench",
    "Decision workbench",
    "Trace a synthetic assessment through the rules and evidence behind its final decision.",
  ],
  [
    "/certificates",
    "Certificate explorer",
    "Read the reasons FinRisk withheld three proposals and download the records.",
  ],
  [
    "/benchmark",
    "FinRiskBench",
    "Try to establish a company’s liquidity position with a limited number of queries.",
  ],
];
export default function Home() {
  return (
    <div className="wrap">
      <LegacyLinks />
      <section className="opening">
        <div className="openingText">
          <div className="eyebrow">Evidence-Constrained Decision Intelligence</div>
          <h1>
            Financial review <br />
            <em>with evidence</em>
          </h1>
          <p className="lead">
            Check the figures in a filing and see which findings need human review.
          </p>
          <p>
            Try a cached company here. In a private workspace, you can analyze a statement, assign
            follow-up work and download a report with its decision certificate.
          </p>
          <div className="actions">
            <Link className="primary" href="/workbench">
              Analyze a company <span aria-hidden>→</span>
            </Link>
            <Link href="/research">Explore the research</Link>
            <Link href="/developers#workspace">Run locally</Link>
          </div>
          <Link className="edition" href="/status">
            v0.5 Research Preview · Level 1
          </Link>
        </div>
        <figure className="plate">
          <div className="plateHeading">
            <span>Fig. 01</span> Minimum cost of a decision
          </div>
          <Legend />
          <Frontier dark known={known} robust={robust} q={50} limit={3} />
          <figcaption>
            At 50% coverage, the minimum fee rises from <b>41/24</b> to <b>41/22</b> (
            {((robust.cost! / known.cost! - 1) * 100).toFixed(2)}%) when joint error is only known
            to lie between 0% and 4%.
          </figcaption>
        </figure>
      </section>
      <div className="modelnote">
        <b>Model assumptions</b>
        <span>
          Two readings with 20% error each. Fees of 1 and 2 units. Conditional error capped at 10%.
          U is the upper endpoint, 4%. These fees are theoretical.
        </span>
        <a href={source + "research/robust/THEORY.md"}>Proof</a>
      </div>
      <section className="spread">
        <div>
          <div className="eyebrow">Financial evidence</div>
          <h2>Inspect a decision</h2>
        </div>
        <div className="directory">
          {index.map(([href, title, desc]) => (
            <Link key={href} href={href}>
              <span>{title}</span>
              <p>{desc}</p>
              <span aria-hidden>→</span>
            </Link>
          ))}
        </div>
      </section>
      <section className="spread">
        <h2>How FinRisk works</h2>
        <div>
          <p className="lead">
            A financial rule or model can propose a decision. Only the assurance engine can
            authorize it.
          </p>
          <p>
            FinRisk maps filing facts to calculations, checks each material claim against its
            sources and tests how the proposal changes when evidence is removed. The certificate
            records the policy, the outcome and the reasons.
          </p>
          <p>
            In a development comparison, both RACE and nominal planning met the risk and budget
            constraints with positive coverage in five of nine settings.{" "}
            <Link href="/research#race">Compare all five methods</Link>.
          </p>
          <Link href="/developers">Run the Python example →</Link>
        </div>
      </section>
    </div>
  );
}
