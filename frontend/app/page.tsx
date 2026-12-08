import Link from "next/link";
import { LegacyLinks } from "../components/LegacyLinks";
import { release } from "../lib/project";
export default function Home() {
  return (
    <div className="wrap">
      <LegacyLinks />
      <section className="opening">
        <div className="openingText">
          <div className="eyebrow">Financial Decision Intelligence</div>
          <h1>
            Financial risk, <em>understood.</em>
          </h1>
          <p className="lead">
            Investigate public companies. Understand the risks. Make
            better-informed decisions.
          </p>
          <p>
            Use your OpenAI or DeepSeek key to review SEC filings. Save the
            evidence and compare companies in your personal workspace.
          </p>
          <div className="actions">
            <Link className="primary" href="/analyze">
              Start Analysis <span aria-hidden>→</span>
            </Link>
            <Link href="/examples">View a complete sample</Link>
            <Link href="/research">Explore the research</Link>
          </div>
          <Link className="edition" href="/status">
            FinRisk {release}
          </Link>
        </div>
        <aside className="plate annualLead">
          <div className="plateHeading">
            Apple Inc. &nbsp; / &nbsp; 10-K &nbsp; / &nbsp; 26 Sep 2026
          </div>
          <h2>Cash generation outpaced earnings</h2>
          <p>
            Operating cash flow rose 30.2% to $145.10 billion. After capital
            spending, $136.06 billion remained.
          </p>
          <p>
            Current assets covered short-term liabilities by just 1.02×. The
            liquidity rule calls for a closer look at upcoming payments.
          </p>
          <Link href="/examples">
            Read the findings and inspect 58 source amounts →
          </Link>
        </aside>
      </section>
      <section className="spread">
        <h2>What changed?</h2>
        <div>
          <p>
            Apple’s operating margin rose from 31.97% to 33.01%. At Home Depot
            it fell from 13.49% to 12.68%. Open the reports to compare cash
            flow, debt and the evidence behind each risk driver.
          </p>
          <Link href="/examples">Browse ten annual assessments →</Link>
        </div>
      </section>
      <section className="spread">
        <h2>Your research workspace</h2>
        <div>
          <p>
            Create a free account with a username and password. Save reports,
            watch companies and compare two assessments side by side.
          </p>
          <div className="actions">
            <a href="/signup">Create account</a>
            <a href="/login">Sign in</a>
            <a href="/dashboard">Dashboard</a>
          </div>
        </div>
      </section>
    </div>
  );
}
