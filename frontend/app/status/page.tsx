import Link from "next/link";
import { PageIntro } from "../../components/PageIntro";
import { pageInfo, source, release } from "../../lib/project";
export const metadata = pageInfo(
  "/status",
  "Online service, supported reports and research validation for FinRisk v0.6.",
);
export default function Page() {
  return (
    <div className="wrap content">
      <PageIntro label="Project status" title={`FinRisk ${release}`}>
        Analyze a public annual filing with your own provider key or read a
        saved report. Each review includes the financial statements used, a risk
        assessment and a decision certificate.
      </PageIntro>
      <section className="spread">
        <h2>Online financial analysis</h2>
        <div>
          <p>
            Coverage varies by issuer. A missing input stays visible in the
            appendix. If the model service fails, the review can still show
            financial results and filing excerpts.
          </p>
          <div className="crosslinks">
            <Link href="/analyze">Analyze a company</Link>
            <Link href="/examples">Read a report</Link>
            <a href={source + "V060_FINAL_PRODUCT_AUDIT.md"}>
              Verification record
            </a>
          </div>
        </div>
      </section>
      <section className="spread">
        <h2>Research evidence · Level 1</h2>
        <div>
          <p>
            The paired cost result is proved under symmetric binary errors. The{" "}
            <Link href="/research">development experiments</Link> provide no
            evidence that RACE consistently beats nominal planning.
          </p>
          <p>
            The <Link href="/filings">filing audit</Link> reads cached facts.
            The workbench shows a synthetic company. The{" "}
            <Link href="/analyze">online review</Link> retrieves public annual
            reports. Private uploads stay in the enterprise workspace.
          </p>
          <p>
            Scores do not estimate default probabilities or credit ratings. A
            valid assurance result is required for a final decision.
          </p>
        </div>
      </section>
      <section className="spread">
        <h2>Independent evaluation</h2>
        <div>
          <p>
            No independent calibration or evaluation cohort has been established
            for the filing audit. The shadow runtime cannot grant authority.
            Financial outcomes, factual accuracy and evidence support require
            different labels.
          </p>
          <p>
            E5 still lacks the verified exclusion list for 270 historical
            companies. No cohort was frozen for this study. A separate protocol
            on the study branch does not resolve that requirement.
          </p>
          <p>
            No external pilot or blinded adjudication has established user
            benefit.
          </p>
          <div className="crosslinks">
            <a href={source + "research/v050/E5_DESIGN_NOTE.md"}>
              E5 governance
            </a>
            <a href={source + "ROBUST_ASSURANCE_CLOSURE_MATRIX.md"}>
              Evidence register
            </a>
            <a href={source + "research/limitations.md"}>Study limitations</a>
          </div>
        </div>
      </section>
    </div>
  );
}
