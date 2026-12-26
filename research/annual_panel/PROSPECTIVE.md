# Recovery validation and remaining evidence gaps

[Fixed plan](PILOT_PROTOCOL.md) · [Paired results](pilot.csv) · [31-issuer ledger](residual.csv) · [Service exercise](service_drill.json) · [Operator guide](../../docs/ANNUAL_ARCHITECTURE.md#prospective-recovery-operations)

**Safety status is PENDING.** Request outcomes are observable immediately. The correctness of an automated clearance requires an independent determination. No live customer traffic, production database or independently adjudicated outcome was supplied to this study.

## A missing capital spending line

The new [retrieval path](../../backend/finrisk/cash_evidence.py) checks a broad productive-assets fact only if the direct capital expenditure input is missing. The SEC Company Facts observation must agree with the issuer's consolidated USD Inline XBRL, including the actual period of operating cash flow. The filing's own SEC FilingSummary.xml must identify a single cash-flow statement. Only a local R-number HTML file in the same accession is allowed. The rendered annual column must confirm a permitted capital spending label, currency, year, scale, outflow sign and amount. A combined software, acquisition or deposit label, conflicting number or unparseable table cannot supply the input.

The previously fixed plan in commit `d36bd4b` identifies 42 issuers before supplemental retrieval. The controls retain the exact same annual input before adding the new evidence. The filing periods are historical. These are newly measured requests to SEC, with no independent future outcome or random assignment to the two screening variants.

| Sample | Eligible attempts | Verified | REVIEW before → after | ABSTAIN before → after | PASS before → after |
|---|---:|---:|---:|---:|---:|
| 42 separate pilot filings | 34 | 13 | 36 → 35 | 6 → 6 | 0 → 1 |
| 43 previously studied filings | 4 | 2 | 20 → 19 | 5 → 4 | 18 → 20 |

The pilot used 66 supplemental fetches in 30,837 cumulative milliseconds. Eight filings were ineligible and 21 attempts supplied no value. In the earlier group, four attempts took 3,749 milliseconds across eight fetches. The comparison includes failures. Withdrawing verification restored REVIEW for 0000055529 and 0001050797 and ABSTAIN for 0000026058. All paired certificates verified. No elevated rule disappeared. These are effects of admitting stronger evidence. Neither a safety rate nor an advantage of reordered requests follows from them.

## Checking the remaining 31 issuers

We reopened 62 annual and six quarterly reports by original digest and stored selected [statement lines](statement_lines.json.gz). Eight cases gain one conditional answer each. Five of these now meet the four-negative rule under additional assumptions. The other **26 remain unresolved**, with 19 debt gaps, 14 revenue gaps and two cash-flow gaps. The categories overlap. The [per-issuer ledger](residual.csv) links the source, lists each deduction and gives a next action. Labels, model training and automatic authorizations remain unchanged by this research.

For seven explicitly inspected closing statements, the [reconciliation](residual.py) starts with a balanced consolidated statement and checks that distinct liability lines reconcile to the total within one reported unit. The scenario excludes the identified trade payables, operating leases, customer liabilities, deferred revenue, taxes, warrants or derivatives from carrying borrowings. We subtract only selected disjoint lines. Generic accruals and other uncertain liabilities stay inside the ceiling. We increase the residual for rounding in each deduction and the total, and reduce the asset denominator by one reporting unit. The prior debt floor is zero. If an excluded liability in fact represents borrowing, the conclusion needs re-examination.

| CIK | Conditional new result | Basis |
|---|---|---|
| 0001613780 | NON_EVENT | Maximum closing debt/assets 7.4813% |
| 0001816581 | NON_EVENT | Maximum 7.6990%, consistent with the dated debt disclosure |
| 0001819848 | NON_EVENT | Maximum 4.7696% if warrants and earnout share obligations are separate from borrowing |
| 0001835022 | NON_EVENT | Maximum 7.2330% under the deferred collaboration revenue exclusion |
| 0001618835 | NON_EVENT | Q1 operating inflow USD 560,000. The USD 57,000 investing outflow statement lists two uses and no receipts. Even allocating the entire outflow to capex leaves the period positive if no receipts were netted. |

The other three debt exclusions leave revenue unresolved. A zero revenue base has undefined percentage growth. A dash or a net cash change alone cannot establish zero expenditures. For 0001807887 the discrepancy between the borrowing statement and a past-due note remains a priority. No numeric substitution was made.

## Independent service exercise

A separate SQLite journal outside the repository recorded real requests through the online analysis path. We initially ran 12 issuers and then extended to the first 36 in ascending CIK order from 2026 Q1 under the productive-assets screen, excluding earlier study issuers. The second process reused the journal. All 36 reports replayed offline. Two had no eligible request. Of 34 recorded attempts, 20 supplied verified evidence. Of the 34, 24 were assigned to training, eight to fixed order and two to adaptive evaluation. One training clearance awaits independent review.

No request order changed in this exercise. There were no competing actions with sufficient history. The [saved aggregate](service_drill.json) records zero adjudications. The exercise checks collection, deduplication, persistence and replay, and cannot estimate a strategy advantage. Its data and the 42-case pilot are isolated from future customer evaluation.

## Reproduction

Run from the repository root with development dependencies. The two checks read the pinned observations, verify both decision certificates where inputs differ, and compare the regenerated ledgers. The pilot stores unchanged inputs once.

```sh
python -m research.annual_panel.residual
python -m research.annual_panel.pilot
```

Optional source checks accept the original primary documents named `<accession>.htm` and supplemental responses named `<accession-without-hyphens>-FilingSummary.xml` or `<accession-without-hyphens>-R<number>.htm`. The URLs and digests are in the [primary observations](primary.json.gz) and [pilot inputs](pilot_inputs.json.gz).

```sh
python -m research.annual_panel.residual --html /path/to/originals
python -m research.annual_panel.pilot --responses /path/to/responses
```
