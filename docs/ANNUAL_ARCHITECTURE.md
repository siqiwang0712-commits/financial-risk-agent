# Annual analysis architecture

[Product checks](ANNUAL_CHECKS.md) · [Validation and data](../research/annual_panel/README.md) · [Online deployment](ONLINE.md) · [Assurance internals](assurance_architecture.md)

The application has one normalized filing and three independent questions. What do the annual rules establish? How does the company compare with peers? How high does it rank on the historical deterioration model? Only the rules and the applicability of their reference can affect a decision.

```mermaid
flowchart TD
  A["SEC 10-K and Inline XBRL"] --> F["Verified filing and comparative columns"]
  F --> S["Corporate or bank checks"]
  F --> P["SIC applicability"]
  F --> T["Nonfinancial ranking"]
  F --> B["Parent capital match"]
  H["FFIEC year-end data"] --> B
  S --> D["Evidence paths and assurance"]
  P --> D
  D --> R["Assessment and certificate"]
  T --> R
  B --> R
  R --> V["Web and downloads"]
```

| Responsibility | Owner | Invariant |
| --- | --- | --- |
| Acquisition and reconciliation | [acquire](../backend/finrisk/acquire.py), [inline](../backend/finrisk/inline.py) | Bind issuer, accession, period, units and source text. Retain conflicts. |
| Rules and bounds | [screening](../backend/finrisk/screening.py), [banking](../backend/finrisk/banking.py) | Exact values or provable bounds. Count alerts among answered questions. |
| Decision eligibility | [annual_decision](../backend/finrisk/annual_decision.py), [industry](../backend/finrisk/industry.py) | Leave the issuer out. Test minimum support and range. Preserve escalations and missing evidence. |
| Decision authority | [agent](../backend/finrisk/agent/orchestrator.py), [assurance](../backend/finrisk/assurance) | Evaluate coverage, contradictions and evidence removal. The annual route has no automated credit authority. |
| Read-only context | [outlook](../backend/finrisk/outlook.py), [regulatory](../backend/finrisk/regulatory.py) | Use archived model or matched consolidated capital returns. No change to alerts, dimension scores or approval. |
| Rendering and verification | [annual brief](../backend/finrisk/annual_brief.py), [annual report](../frontend/components/AnnualReport.tsx), [downloads](../backend/finrisk/exports.py), [verifier](../scripts/verify_online.py) | Recompute from the same frozen inputs. Browser scenarios stay local. A digest checks integrity without authenticating the filing. |

## Data lifecycle

The [offline pipeline](../research/annual_panel) downloads and checks archives, extracts rows, fits a model, writes predictions, evaluates outcomes and generates reference tables. The live package reads three compact hash-pinned artifacts. It never needs to fetch a bulk archive or fit a model during a user request. Keep previous reference bytes for legacy download verification. A revised peer period or a new regulatory release requires a versioned rebuild, test rerun and snapshot refresh.

The API returns `assessment.annual_screen` with `checks`, `admitted`, `peers`, `outlook` and `regulatory`. Missing context stays null. An applicable nonfinancial filing may publish a historical percentile. Banks may publish a consolidated year-end FR Y-9C match. The six bank checks use a different set of inputs, so capital percentiles alone cannot validate their decision range. The same-period regulatory snapshot may contain subsequent revisions and is never a point-in-time predictor.

## Release checks

1. Reproduce the [public panel](../research/annual_panel/README.md#reproduce). Compare committed predictions before evaluation. The offline CI test recomputes discrimination from the paired files, verifies issuer separation and reconstructs outcomes.
2. Check every archived JSON and certificate with `python -m scripts.verify_online`. Compare report decisions, alerts, unmatched cases and percentage units. For legacy downloads the verifier selects the archived reference identity.
3. Regenerate the preview identity with `python -m scripts.preview_identity`. Pin the web dependency to a reachable commit containing the runtime. Run Python CI, frontend checks, production build and image checks before promoting any candidate.
4. Keep [independent calibration](../scripts/annual_calibration.py) blocked until the E5 protocol, identities and isolation evidence exist. A successful retrospective build confers no additional decision authority.
