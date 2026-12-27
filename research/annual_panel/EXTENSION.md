# Online retrieval extension and evidence review

[Predeclared plan](EXTENSION_PLAN.md) · [Per-issuer observations](extension.csv) · [Paired screens](extension_pairs.csv) · [26 follow-ups](targeted.csv) · [Production operations](../../docs/ANNUAL_ARCHITECTURE.md#hosted-validation)

These are newly timed SEC requests on historical disclosures. Production and preview have separate PostgreSQL branches. This research used a third, isolated PostgreSQL database and a separate file for exact-accession retries. It supplies **zero** independently reviewed production outcomes. The 300-per-arm validation remains pending.

## Request extension

Commit `f21e48d` fixed the 203 issuers, acquisition code and additional exact labels before requests. The online service selected the intended 10-K for 199. Fifty-four had no eligible action. Of 145 matching attempts, 70 (48.28%) obtained corroborated evidence. A failed acquisition still consumes budget. Per-request cost below is actual elapsed milliseconds, capped at 5,000 when summed.

| Assignment | Attempts | Verified | Capped ms | Decision gains | Order changes |
|---|---:|---:|---:|---:|---:|
| Fixed | 36 | 15 | 27,861 | 1 | 0 |
| Adaptive | 31 | 14 | 26,407 | 3 | 0 |
| Training | 78 | 41 | 70,680 | 2 | 0 |

The service journal initially recorded 148 attempts across all requested identifiers. Three returned a different accession. The fourth unmatched case had no filing for the requested year. We kept all four failures in the [original cohort](extension.csv), excluded unrelated filings from matched results, and retained both successful and unsuccessful acquisitions. No request order changed, so the assignment differences cannot establish strategy superiority. Three other filings could have contributed to subsequent training estimates in this isolated run.

The optional Python `analyze(..., accession=...)` now binds the accession before supplemental retrieval. Four separate retries returned the intended filings. Two years actually ended in early January 2026. All four certificates verified. These retries did not replace any first-run failures.

| CIK | Exact accession | Actual period end | Recovery | Screen |
|---|---|---|---|---|
| 0000217346 | 0000217346-26-000006 | 2026-01-03 | VERIFIED | ABSTAIN |
| 0001121484 | 0001121484-26-000007 | 2025-12-31 | VERIFIED | REVIEW |
| 0001336920 | 0001336920-26-000030 | 2026-01-02 | UNAVAILABLE | ABSTAIN |
| 0001466593 | 0001466593-26-000008 | 2025-12-31 | VERIFIED | PASS |

## Decision effects

For the 70 verified filings, compare the same frozen annual inputs with the supplemental expenditure observation and its source removed, then restored. A REVIEW count includes one ABSTAIN that moved to REVIEW. The other 129 matched cases contribute the same decisions to both sides. The control here omits the entire supplemental expenditure route. This comparison does not isolate the incremental effect of the seven additional labels.

A separate screen used all 11 disjoint industrial filings matching the [plan](EXTENSION_PLAN.md). Change only the version of the debt proof. A fully verified noncurrent component is permitted when the balance sheet balances and it fits inside total liabilities less current liabilities. Total liabilities remain the upper bound on funded debt. The amount of debt is never estimated from that component. Prior certificates keep v1 behavior.

| Matched sample | REVIEW | ABSTAIN | PASS |
|---|---:|---:|---:|
| 199 matched reports, supplemental expenditure absent → present where verified | 173 → 171 | 26 → 22 | 0 → 6 |
| 11 component checks, ceiling v1 → v2 | 3 → 2 | 2 → 1 | 6 → 8 |

All eight incremental clearances revert to withholding after removal of the supporting verification. No high or critical alert disappeared. The 11 cases include a debt conflict that stayed ABSTAIN. Neither clearance volume nor reproducible certificates determine the false-clearance rate.

## Follow-up on 26 unresolved issuers

We checked 52 annual and four quarterly filings against the pinned primary digests. The [side-by-side statements and note extracts](comparatives.json.gz) support independent review of each [conditional finding](targeted.csv). Four scenarios imply a deterioration event, six imply a non-event and 16 remain unknown. These distinctions concern the historical five-condition endpoint. They never replace production screens, ground truth or training labels.

- The [calculation](targeted.py) checks both asset columns, disjoint liability lines and both totals. It counts reported funded borrowings, notes and convertible principal at carrying amounts. It excludes trade balances, deferred revenue, operating leases, taxes and nonborrowings. Ambiguous financing lines range from zero to their full amounts. For five accrual breakdowns the unallocated residual stays in the ceiling. Each included amount and the denominator get a full unit of rounding allowance. The scenario assumes the displayed classifications are complete, accounting dashes on explicit debt lines denote nil, and the two comparative columns have the same scope. A preliminary 10 percentage point test uses the entire interval.
- For 0001807887 the USD 3,212,500 past-due amount was only a subset. USD 362,500 + 613,985 + 2,850,000 − 21,875 reconciles to USD 3,804,610 net principal. The USD 751,000 related-party row is separate. For 0001589150 the statement detail fell USD 2 short of the total. The debt question stays open.
- For 0001130166 the current filing reports total revenue of USD 747,000 and 43,000 across different activities. The scenario accepts the consolidated comparison. For 0000061004 a segment reconciliation and its consolidated column show dashes for capital expenditures. Only if they signify nil does positive operating cash exclude two consecutive negative periods. The second cash case lacks such a breakdown.
- A zero revenue base keeps percentage growth undefined. Absence of product sales does not exclude licensing revenue. The file retains conditions still unknown even when the remaining conditions determine the endpoint.

## Reproduction

Run from the checkout with development and research dependencies. The first two commands are offline CI checks. The final two optionally check the original SEC documents or downloaded report files named by accession.

```sh
python -m research.annual_panel.targeted
python -m research.annual_panel.extension
python -m research.annual_panel.targeted --html /path/to/primary
python -m research.annual_panel.extension --reports /path/to/reports
```
