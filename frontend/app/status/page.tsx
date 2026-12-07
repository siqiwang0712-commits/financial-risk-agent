import Link from "next/link";
import { PageIntro } from "../../components/PageIntro";
import { pageInfo, source } from "../../lib/project";
export const metadata = pageInfo(
  "/status",
  "Scientific scope, calibration limits and validation requirements for the FinRisk research preview.",
);
export default function Page() {
  return (
    <div className="wrap content">
      <PageIntro label="Project status" title="Level 1 research preview">
        The v0.5 research mechanisms have implementation checks. The stable runtime remains v0.4.2,
        with a heuristic policy and uncalibrated risk index.
      </PageIntro>
      <section className="spread">
        <h2>What the evidence supports</h2>
        <div>
          <p>
            The paired cost result is proved under symmetric binary errors. The{" "}
            <Link href="/research">development experiments</Link> provide no evidence that RACE
            consistently beats nominal planning.
          </p>
          <p>
            The <Link href="/filings">filing audit</Link> reads cached facts. The workbench shows a
            synthetic company. The <Link href="/analyze">online review</Link> retrieves public annual reports. Private uploads stay in the enterprise workspace.
          </p>
          <p>
            Scores do not estimate default probabilities or credit ratings. A valid assurance result
            is required for a final decision.
          </p>
        </div>
      </section>
      <section className="spread">
        <h2>Independent evaluation</h2>
        <div>
          <p>
            No independent calibration or evaluation cohort has been established for the filing
            audit. The shadow runtime cannot grant authority. Financial outcomes, factual accuracy
            and evidence support require different labels.
          </p>
          <p>
            E5 still lacks the verified exclusion list for 270 historical companies. No cohort was
            frozen for this preview. A separate protocol on the study branch does not resolve that
            requirement.
          </p>
          <p>No external pilot or blinded adjudication has established user benefit.</p>
          <div className="crosslinks">
            <a href={source + "research/v050/E5_DESIGN_NOTE.md"}>E5 governance</a>
            <a href={source + "ROBUST_ASSURANCE_CLOSURE_MATRIX.md"}>Evidence register</a>
            <a href={source + "research/limitations.md"}>Study limitations</a>
          </div>
        </div>
      </section>
    </div>
  );
}
