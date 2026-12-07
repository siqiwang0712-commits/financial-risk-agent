"""Run with the installed research extra and no server, API key or network."""

from finrisk.assurance.sdk import (
    AcquisitionPlanner,
    World,
    upper,
    verify_decision_certificate,
)
from finrisk.llm import MockNarrativeProvider
from finrisk.pipeline import FinRiskPipeline


def main():
    print("One-sided upper bound", upper(0, 59, 0.05))
    p = AcquisitionPlanner(
        (1, 1, 1),
        ({0, 1}, {2}),
        (World(99, (1, 1, 0), False), World(1, (1, 1, 1), True)),
    )
    for method in ("greedy", "information", "dependency", "dp"):
        print(method, p.solve(2, 2, method), p.trace((1, 1, 0), 2, 2, method=method))
    engine = FinRiskPipeline(provider=MockNarrativeProvider())
    assessment = engine.assess(
        "Example", 2025, {"cash": 100.0, "current_liabilities": 20.0}
    )
    output = engine.decide(assessment)
    if not verify_decision_certificate(
        output["decision_certificate"], engine.assurance.policy
    ):
        raise RuntimeError("certificate rejected")
    print(output["final_decision"], output["assurance"]["reason_codes"])


if __name__ == "__main__":
    main()
