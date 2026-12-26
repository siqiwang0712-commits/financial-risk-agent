# Disagreement audit at 165 reviews

[Issuer ledger](review.csv) · [Amounts and accession trail](review.json) · [Code](review.py) · [Selection study](SELECTION.md)

## What the archived filings can answer

We reopened all 130 unknown outcomes unique to either top-165 list. The 67 tree-only and 63 logistic-only issuers came from the original 823-company test partition. We checked the nine SEC Financial Statement Data Sets from 2024 Q3 through 2026 Q3 against [the original digests](sources.json). For every issuer we recomputed the locked label, outcome accession, availability time, cash-flow source IDs and five-condition vector. All matched. The review function uses filing observations and the frozen endpoint. It does not rank by model score or use the other model's outcome as evidence.

| Disposition | Tree only | Logistic only | Total | Next action |
|---|---:|---:|---:|---|
| Next fiscal year's report after the window | 21 | 20 | 41 | Retain unknown. A longer horizon needs a separate endpoint. |
| Next fiscal year absent from eligible archive rows | 10 | 25 | 35 | Check issuer continuity and archive coverage separately. No inference of delisting. |
| Same-day availability | 1 | 0 | 1 | Exclude at the original time resolution. |
| Classification under extra assumptions | 13 | 6 | 19 | Validate assumptions and source periods. |
| Still needs facts under those assumptions | 22 | 12 | 34 | Retrieve missing conditions. |

CIK 0001498067 filed FY2023 and FY2024 reports on 2025-09-03. Both were available at the same day-end cutoff under the frozen convention. Reordering by accession cannot create future evidence. The 77 timing and availability cases remain in the missing-label bounds even when taken out of the immediate accounting queue.

## Sensitivity analysis only

The original rule requires at least two of five adverse conditions. A non-event requires at least four verified negatives. We explored two extra accounting assumptions on the 53 incomplete condition vectors. We preserve all known conditions and leave the source archives, predictions, labels and screening permissions intact.

1. Assume capital expenditure is a nonnegative payment. A negative operating cash flow then proves negative free cash flow even if capex is missing. No zero was imputed. Conflicting observations and mismatched durations do not supply a sign. This condition yields 18 additional **conditional** events, 13 for trees and 5 for logistic.
2. Assume carrying debt lies between zero and total liabilities when both balance sheets have positive assets. Use the full feasible interval for the change in debt/assets and keep near-boundary cases unresolved. CIK 0001826660 reports next-year liabilities of USD 3,243,571 and assets of USD 140,637,048. Even with prior debt of zero, the increase cannot reach ten percentage points. This supplies one conditional non-event for logistic.

**Period overlap matters.** All 18 cases use first-quarter and six-month year-to-date operating flows. In 17 cases the second cumulative amount is more negative than the first. For CIK 0002057381 it rises from −69,494 to −60,126. The incremental operating flow is positive, so its sign alone cannot prove negative standalone second-quarter free cash flow. Retain the original reported-duration convention for the exercise. Never interpret this as two independent negative quarters.

| Scenario | Difference in known hits, trees minus logistic | Remaining unknown on each exclusive list | Possible difference |
|---|---:|---:|---:|
| Locked outcomes | −2 | 67 / 63 | −65 to +65 |
| Both additional assumptions | +6 | 54 / 57 | −51 to +60 |

Neither interval establishes superiority. These are worst-case missing-label bounds, not confidence intervals. The conditional exercise is post hoc. There was no independent human sign-off, refitting, prospective validation or change in the original 556 unknown outcomes.

## Review budget

Of the 34 remaining cases, 17 have a single unknown condition. A substantiated answer to that condition would settle the composite under the stated assumptions. Across all 34, the most frequent gaps concern debt (31), revenue (18) and cash flow (3). Counts overlap. Reviewers should confirm the same basis of debt, the context and consolidation scope, and the availability of both reports before interpreting a change. Keep a record of unresolved issues.

## Reproduction

Use the quarterly archives named in the output. An existing complete panel download also works. Run these commands from the repository root. Without the write flag the replay compares all committed outputs byte for byte.

```sh
python -m research.annual_panel.review /path/to/archives
python -m pytest tests/test_review_study.py
```

Only the nine local SEC archives enter the result. The optional `--write` flag regenerates both ledgers and the compact browser summary.
