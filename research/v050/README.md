# Statistical Decision Assurance · Level 1

[Offline demo](../../examples/preview.py) · [Production build with bundled synthetic data](workbench.png) · [Certificate example](cases/f-2023.json)

```mermaid
flowchart TD
  F["Filing and provider facts"] --> P["Metrics, rules and agent"]
  P --> D["Proposal"]
  D --> A["AssuranceEngine"]
  A --> V{"Valid AssuranceResult?"}
  V -->|Yes| C["Decision and certificate"]
  V -->|No| X["Block publication"]
  F -.-> G["Research evidence graph"]
  G -.-> S["Outage and acquisition scenarios"]
  H["Independent calibration rows"] -.-> R["Research policy screening"]
```

The graph, planner and statistical screens are importable from finrisk.assurance.sdk. No research result is accepted as an authorization token. The current API schema and enterprise store are unchanged.

| Question | Evidence |
|---|---|
| What changes when access to source identity is delayed? | [Model](MATHEMATICAL_FRAMEWORK.md) and [proofs A–C](THEOREM_AND_PROOF_REGISTRY.md) |
| What was already known? | [Prior-work matrix](../novelty/NOVELTY_AUDIT.md) |
| Can I replay a selector or an outage? | [Risk contract](STATISTICAL_ASSURANCE_SPEC.md), [graph](EVIDENCE_DEPENDENCY_SPEC.md), [planner](ACQUISITION_ALGORITHM_SPEC.md) |
| Did the heuristic win? | [Design](EXPERIMENT_PROTOCOL.md), [measurements](EXPERIMENT_RESULTS.md), [reproduction](REPRODUCIBILITY_REPORT.md) |
| Can I evaluate another agent? | [FinRiskBench](../finriskbench/README.md) and [pilot forms](EXTERNAL_VALIDATION_STATUS.md) |
| Is E5 open? | [Branch-specific decision](E5_DESIGN_NOTE.md) and [blockers](REMAINING_BLOCKERS.md) |
| Can this be deployed? | [Release audit](FINAL_RELEASE_AUDIT.md), [security](SECURITY_AUDIT.md), [migration](MIGRATION_GUIDE.md) |

### Reproduce a common failure

```python
from finrisk.assurance.sdk import EvidenceGraph, Node

g = EvidenceGraph(tuple(
    Node(str(i), "raw", "SEC", "filing", "2025-01-01T00:00:00Z", "1")
    for i in range(4)
))
assert all(len(g.active({str(i)})) >= 2 for i in range(4))
assert not g.active(g.group("source", "filing"))
```

The threshold is illustrative. For a financial proposal call g.proposal with dependencies_from_paths and a verified mapping from each evidence ID to its graph node. Compare the second tuple element. Only AssuranceEngine.evaluate followed by authorize can produce a live result. Contributions should include an independently checkable failure case, the access and cost model, and a command reproducing any numeric claim.
