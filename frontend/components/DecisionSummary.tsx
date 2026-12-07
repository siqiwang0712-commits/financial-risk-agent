import { authorizedDecision, displayReliability, displayScore } from "../lib/presentation.mjs";
import type { AssessmentPayload } from "../lib/types";

interface Props {
  payload: AssessmentPayload;
}

function Cell({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className={`stripCell${tone ? ` ${tone}` : ""}`}>
      <small>{label}</small>
      <b>{value}</b>
    </div>
  );
}

export function DecisionSummary({ payload }: Props) {
  const agent = payload.agent;
  const epistemics = agent?.epistemics;
  const proposed = payload.proposed_decision || agent?.proposed_decision || "ABSTAIN";
  const decision = authorizedDecision(payload);
  const assurance = payload.assurance || agent?.assurance;

  return (
    <section className="decisionSummary">
      <div className="decisionHero">
        <div>
          <small>Final decision</small>
          <h2>{decision}</h2>
          <p>
            {payload.company} · FY{payload.reporting_period}
          </p>
        </div>
        <div>
          <small>Proposal</small>
          <b>{proposed}</b>
          <p>
            Heuristic score {displayScore(payload.overall_score)}
            {payload.overall_score === null ? "" : "/100"} · {payload.risk_level}
          </p>
        </div>
        <div>
          <small>Assurance</small>
          <b>{assurance?.assurance_status ?? "FAILED"}</b>
          <p>{assurance?.automation_allowed ? "Automation allowed" : "Automation withheld"}</p>
        </div>
      </div>
      <p>
        {displayReliability(
          epistemics?.calibration_status ?? payload.reliability_status ?? "UNCALIBRATED",
          epistemics?.reliability ?? null,
        )}
      </p>
      <div className="decisionStrip">
        <Cell label="Evidence support" value={assurance?.evidence_assurance.state ?? "UNKNOWN"} />
        <Cell
          label="Evidence robustness"
          value={assurance?.evidence_fragility.state ?? "NOT ESTIMABLE"}
        />
        <Cell
          label="Distribution validity"
          value={assurance?.distribution_validity.state ?? "UNKNOWN"}
        />
        <Cell label="Policy status" value={assurance?.policy_status ?? "HEURISTIC POLICY"} />
      </div>

      {payload.legacy_weighted_score !== undefined && payload.legacy_weighted_score !== null ? (
        <p className="legacyNote">
          Earlier expert-weighted score for comparison <b>{payload.legacy_weighted_score}</b>.
        </p>
      ) : null}
    </section>
  );
}
