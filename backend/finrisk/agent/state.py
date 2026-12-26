from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class AgentStatus(StrEnum):
    UNDERSTANDING = "UNDERSTANDING"
    PLANNING = "PLANNING"
    COLLECTING = "COLLECTING_EVIDENCE"
    ANALYZING = "ANALYZING"
    CROSS_CHECKING = "CROSS_CHECKING"
    VERIFYING = "VERIFYING"
    REFLECTING = "REFLECTING"
    SYNTHESIZING = "SYNTHESIZING"
    COMPLETED = "COMPLETED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class PlanStep:
    id: str
    phase: str
    tool: str
    purpose: str


@dataclass
class ToolCallTrace:
    step_id: str
    phase: str
    tool: str
    status: str
    summary: str
    evidence_ids: list[str] = field(default_factory=list)
    error: str | None = None
    latency_ms: int = 0


@dataclass
class MaterialConclusion:
    claim: str
    reason: str
    tool: str
    rationale: str
    confidence: float
    evidence: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class AgentState:
    company: str
    fiscal_year: int
    status: AgentStatus = AgentStatus.UNDERSTANDING
    plan: list[PlanStep] = field(default_factory=list)
    trace: list[ToolCallTrace] = field(default_factory=list)
    conclusions: list[MaterialConclusion] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    reflection: list[str] = field(default_factory=list)
    assessment: dict[str, Any] | None = None
    risk_score: float | None = None
    confidence: float = 0.0
    confidence_semantics: str = "LEGACY_EVIDENCE_QUALITY_INDEX_NOT_PROBABILITY"
    evidence_coverage: float = 0.0
    risk_severity: str = "unknown"
    risk_trajectory: str = "insufficient_history"
    proposed_decision: str = "ABSTAIN"
    decision: str = "ABSTAIN"
    model_disagreement: float = 0.0
    fusion: dict[str, Any] = field(default_factory=dict)
    decision_trace: dict[str, Any] = field(default_factory=dict)
    analysis_snapshot: dict[str, Any] = field(default_factory=dict)
    decision_bundle: dict[str, Any] = field(default_factory=dict)
    role_review: dict[str, Any] = field(default_factory=dict)
    epistemics: dict[str, Any] = field(default_factory=dict)
    component_telemetry: list[dict[str, Any]] = field(default_factory=list)
    assurance: dict[str, Any] = field(default_factory=dict)
    decision_certificate: dict[str, Any] = field(default_factory=dict)

    def transition(self, target: AgentStatus) -> None:
        terminal = {
            AgentStatus.COMPLETED,
            AgentStatus.INSUFFICIENT_EVIDENCE,
            AgentStatus.REVIEW_REQUIRED,
            AgentStatus.FAILED,
        }
        if self.status in terminal:
            raise ValueError(f"cannot transition from terminal state {self.status}")
        self.status = target

    def decision_summary(self) -> dict[str, Any]:
        """Same projection for persisted snapshots and their offline replay."""
        return {
            "risk_severity": self.risk_severity,
            "risk_trajectory": self.risk_trajectory,
            "evidence_coverage": self.evidence_coverage,
            "epistemics": self.epistemics,
            "decision_trace": self.decision_trace,
            "proposed_decision": self.proposed_decision,
            "assurance": self.assurance,
            "final_decision": self.decision,
            "decision": self.decision,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
