"use client";
import { useState } from "react";
import { AgentTrace } from "./AgentTrace";
import { AssurancePanel } from "./AssurancePanel";

import { DecisionPaths } from "./DecisionPaths";
import { DecisionSummary } from "./DecisionSummary";
import { DimensionGrid } from "./DimensionGrid";
import { EvidenceTrail } from "./EvidenceTrail";
import { TelemetryPanel } from "./TelemetryPanel";
import { WhyDecision } from "./WhyDecision";
import { DEMO_FIXTURE } from "../lib/demoFixture";

type TabKey =
  "overview" | "assurance" | "dimensions" | "evidence" | "paths" | "trace" | "telemetry";

const TAB_LABEL: Record<TabKey, string> = {
  overview: "Decision logic",
  assurance: "Assurance",
  dimensions: "Risk dimensions",
  evidence: "Evidence chain",
  paths: "Decision paths",
  trace: "Agent execution",
  telemetry: "Telemetry",
};

const keys = Object.keys(TAB_LABEL) as TabKey[];
export function Workbench() {
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const assessment = DEMO_FIXTURE.assessment,
    agent = assessment.agent,
    trace = agent?.decision_trace;
  return (
    <div className="work">
      <DecisionSummary payload={assessment} />
      <div className="selector" role="tablist" aria-label="Assessment sections">
        {keys.map((key, i) => (
          <button
            key={key}
            id={"tab-" + key}
            role="tab"
            aria-selected={activeTab === key}
            tabIndex={key === activeTab ? 0 : -1}
            aria-controls="tab-panel"
            onClick={() => setActiveTab(key)}
            onKeyDown={(ev) => {
              const position: Record<string, number> = {
                ArrowLeft: (i + keys.length - 1) % keys.length,
                ArrowRight: (i + 1) % keys.length,
                Home: 0,
                End: keys.length - 1,
              };
              if (!(ev.key in position)) return;
              ev.preventDefault();
              const next = keys[position[ev.key]];
              setActiveTab(next);
              document.getElementById("tab-" + next)?.focus();
            }}
          >
            {TAB_LABEL[key]}
          </button>
        ))}
      </div>
      <div
        className="tabBody"
        id="tab-panel"
        role="tabpanel"
        aria-labelledby={`tab-${activeTab}`}
        tabIndex={0}
      >
        {activeTab === "overview" ? <WhyDecision payload={assessment} /> : null}
        {activeTab === "assurance" ? (
          <AssurancePanel
            assurance={assessment.assurance}
            certificate={assessment.decision_certificate}
          />
        ) : null}
        {activeTab === "dimensions" ? <DimensionGrid dimensions={assessment.dimensions} /> : null}
        {activeTab === "evidence" && agent ? (
          <EvidenceTrail conclusions={agent.conclusions} />
        ) : null}
        {activeTab === "paths" && trace ? <DecisionPaths trace={trace} /> : null}
        {activeTab === "trace" && agent ? (
          <AgentTrace plan={agent.plan} trace={agent.trace} status={agent.status} />
        ) : null}
        {activeTab === "telemetry" && agent ? (
          <TelemetryPanel items={agent.component_telemetry} />
        ) : null}
      </div>
    </div>
  );
}
