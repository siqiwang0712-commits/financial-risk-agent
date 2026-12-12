import Link from "next/link";
import { LegacyLinks } from "../components/LegacyLinks";
import apple from "../public/examples/apple.json";

const { filing, inputs, assessment } = apple;
const cash = [
  [filing.previous.period, inputs.previous.operating_cash_flow],
  [filing.period, inputs.current.operating_cash_flow],
] as const;
const maximum = Math.max(...cash.map(([, value]) => value));

export default function Home() {
  return (
    <div className="wrap">
      <LegacyLinks />
      <section className="opening">
        <div className="openingText">
          <div className="eyebrow">SEC annual filings</div>
          <h1>
            Financial review <br />
            <em>with evidence</em>
          </h1>
          <p className="lead">
            Compare two years of results, spot risks and trace the numbers back
            to the company’s filing.
          </p>
          <div className="actions">
            <Link className="primary" href="/analyze">
              Analyze a company <span aria-hidden>→</span>
            </Link>
            <Link href="/examples">Explore sample reports</Link>
          </div>
          <p>
            Live disclosure reviews use your OpenAI or DeepSeek key. Samples are
            free to explore.
          </p>
        </div>
        <aside className="plate">
          <div className="plateHeading">
            Apple Inc.{" "}
            <span>
              {filing.form} · {filing.period}
            </span>
          </div>
          <h2>
            Operating cash flow rose{" "}
            {(
              assessment.metrics.operating_cash_flow_growth.value * 100
            ).toFixed(1)}
            %
          </h2>
          <dl className="cashChart">
            {cash.map(([date, amount]) => (
              <div key={date}>
                <dt>{date.slice(0, 4)}</dt>
                <dd>
                  <svg aria-hidden="true" width="100%" height="18">
                    <rect
                      width={(100 * amount) / maximum + "%"}
                      height="18"
                      fill="currentColor"
                    />
                  </svg>
                  <span>${(amount / 1e9).toFixed(2)}B</span>
                </dd>
              </div>
            ))}
          </dl>
          <p>
            Even with stronger cash flow, Apple held just $
            {assessment.metrics.current_ratio.value.toFixed(2)} in current
            assets for every $1 of current liabilities. Which payments fall due
            first?
          </p>
          <Link href="/examples">Inspect Apple’s liquidity →</Link>
        </aside>
      </section>
    </div>
  );
}
