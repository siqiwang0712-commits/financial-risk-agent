import Link from "next/link";
import { pageInfo, source, setup, code } from "../../lib/project";
import { PageIntro } from "../../components/PageIntro";
import { Copy } from "../../components/Actions";
export const metadata = pageInfo(
  "/developers",
  "Install FinRisk, run the Python SDK offline and reproduce results from the project branch.",
);
const sdk = `from finrisk.assurance.sdk import robust_pair

cost, single, both = robust_pair(.2, 0, .04, .1, .5)
print(cost, single, both)  # 41/22 7/44 25/44`;
export default function Page() {
  return (
    <div className="wrap content">
      <PageIntro label="Developers" title="Run FinRisk locally">
        Use a fresh Python 3.11 or 3.12 environment. The offline example needs
        no API key or database.
      </PageIntro>
      <section id="workspace">
        <h2>Private workspace</h2>
        <p>
          Start in the repository root on the v0.5.1 branch. Use Python 3.11 or
          3.12, Node 22 or 24 and Docker Compose for local PostgreSQL.
        </p>
        <pre>{`python -m pip install -c requirements.lock ".[postgres]"
(cd frontend && npm ci && npm run build)
python -m scripts.workspace --check
python -m scripts.workspace --offline`}</pre>
        <p>
          Open the loopback address printed at startup and sign in with the
          private code file. Choose Historical cache and enter AAPL. Omit{" "}
          <code>--offline</code> to configure OpenAI. Live SEC retrieval needs a
          service contact. External PDF review is off by default.
        </p>
        <a href={source + "docs/WORKSPACE.md"}>
          Deployment, access and API guide
        </a>
      </section>
      <section>
        <h2>Install the project branch</h2>
        <pre>{setup}</pre>
        <Copy text={setup} label="Copy commands" />
        <p>
          The example computes a one-sided risk bound and checks a saved
          abstention. Use <code>python -m scripts.verify_v050 --ci</code> to
          check release metadata and historical evidence.
        </p>
      </section>
      <section>
        <h2>Price a paired decision</h2>
        <pre>{sdk}</pre>
        <Copy text={sdk} label="Copy Python" />
        <p>
          The result gives the expected fee and the fractions assigned to one or
          two purchases. An infeasible target returns <code>None</code>. Only
          the assurance engine can authorize a decision.
        </p>
        <a href={source + "backend/finrisk/assurance/sdk.py"}>
          Python interface
        </a>
      </section>
      <section className="spread">
        <h2>Run the website</h2>
        <div>
          <p>
            In the checkout, use Node.js 22 or 24. The public examples read
            bundled data.
          </p>
          <pre>npm ci --prefix frontend{"\n"}python -m scripts.annual</pre>
          <p>
            Install the Python project first. Open{" "}
            <code>http://127.0.0.1:3000</code>. For live analysis, configure
            FINRISK_SEC_USER_AGENT with your SEC contact. To run the private API
            and database, follow the{" "}
            <a href={source + "docs/CONTAINER_RELEASE.md"}>container guide</a>.
          </p>
          <div className="crosslinks">
            <a href={source + "docs/API_REFERENCE.md"}>API reference</a>
            <Link href="/research#replication">Reproduction</Link>
            <a href={source + "CONTRIBUTING.md"}>Contributing</a>
            <a href={code}>GitHub</a>
          </div>
        </div>
      </section>
    </div>
  );
}
