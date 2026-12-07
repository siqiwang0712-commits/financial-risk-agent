"""Importable without a server. Only the existing engine can authorize."""

from typing import Protocol, TypeVar

from . import (
    AssuranceEngine,
    AssuranceInput,
    AssuranceResult,
    DecisionCertificate,
    verify_decision_certificate,
)
from .acquisition import AcquisitionPlanner, World
from .evidence import assess_evidence, dependencies_from_paths
from .evidence_graph import EvidenceGraph, Node
from .risk_control import (
    BudgetDesign,
    Row,
    Study,
    calibrate,
    qualify_budget,
    replay,
    upper,
    validate_selected,
)

T_co = TypeVar("T_co", covariant=True)


class EvidenceProvider(Protocol[T_co]):
    def fetch(self, key: str, *, timeout: float) -> T_co: ...


class DecisionPolicy(Protocol):
    def __call__(self, active: frozenset[str]) -> str: ...


class LossFunction(Protocol):
    def __call__(self, proposal: str, outcome: str) -> float: ...


__all__ = [
    "AcquisitionPlanner",
    "AssuranceEngine",
    "AssuranceInput",
    "AssuranceResult",
    "BudgetDesign",
    "DecisionCertificate",
    "DecisionPolicy",
    "EvidenceGraph",
    "EvidenceProvider",
    "LossFunction",
    "Node",
    "Row",
    "Study",
    "World",
    "assess_evidence",
    "calibrate",
    "dependencies_from_paths",
    "qualify_budget",
    "replay",
    "upper",
    "validate_selected",
    "verify_decision_certificate",
]
