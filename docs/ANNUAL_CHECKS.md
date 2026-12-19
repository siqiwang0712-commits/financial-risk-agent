# Annual checks and partial evidence

Start with the [Apple report](../frontend/public/examples/apple.pdf). It shows positive working capital of USD 3,942 million. Hold current liabilities fixed and reduce the realizable value of current assets by 5%. The surplus becomes a USD 4,750.85 million shortfall. The crossover is about 2.27%. This scenario tests a balance sheet identity. It does not predict a cash loss or change the saved assessment.

In the [Home Depot report](../frontend/public/examples/home-depot.pdf), capital expenditure lacks a verified amount. The free cash flow check stays open. It triggers precisely when the magnitude of spending exceeds USD 16,325 million. The next step is to verify that one amount in the cash flow statement.

## From source to answer

1. [Acquisition](../backend/finrisk/acquire.py) binds the issuer, filing, dates and units. [Inline reconciliation](../backend/finrisk/inline.py) excludes dimensional contexts. If values differ, the finest disclosed point must occur in both sources. Each coarser value must be strictly within half its declared rounding increment of that point. Conflicts at equal precision, ties and missing precision on differing amounts stay unresolved. This is a conservative matching rule for this application. Company Facts and Inline XBRL reflect the same filing.
2. [Screening](../backend/finrisk/screening.py) reconstructs verified current-period USD inputs from the frozen evidence. It reuses the [metric definitions](../backend/finrisk/metrics.py) and [rule conditions](../rules/rules.json). A ratio requires a positive denominator. A clear result means the specific threshold was not crossed. It conveys no company-wide approval.
3. [The brief](../backend/finrisk/annual_brief.py) supplies the web view and downloads. The JSON carries the per-question basis and any missing input threshold. CSV fields prefixed with `check_` separate a bound from the original point estimate. The verifier recomputes the checks when present so older records remain readable. The certificate continues to cover frozen inputs and the assessment. It does not sign the presentation or the interactive scenario.

| Condition | Alert | What can be known with a missing input |
| --- | --- | --- |
| LIQ_002 | Current assets / current liabilities < 1.25 | Requires both balances |
| LIQ_003 | (Current assets − inventory) / current liabilities < 0.75 | The current ratio is an upper bound if inventory is nonnegative |
| SOL_002 | Debt / assets > 0.50 | Term debt / assets is a lower bound if separate short borrowings are nonnegative |
| PRO_002 | Operating income / revenue < 0.03 | Requires both amounts |
| CFL_002 | Operating cash flow − absolute capital expenditure < 0 | Operating cash flow is an upper bound |
| CFL_007 | Operating cash flow / net income < 0.80 | Requires positive earnings |

Only an upper bound below a low threshold or a lower bound above a high threshold establishes an alert. Otherwise the system can solve for the missing amount. For example, inventory must exceed current assets minus 0.75 times current liabilities. Equality leaves a strict trigger off. A conditional answer remains open and contributes nothing to answered coverage.

A term balance already includes current maturities. Standalone short borrowings take precedence over commercial paper. A missing or disputed short balance cannot be replaced by zero. The [Microsoft 2025 10-K](https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm) reports comparative 2024 amounts of 44,937 and 6,693 million USD in term and short debt. The [regression fixture](../tests/test_annual_checks.py) reconstructs a precision difference and checks 51,630 / 512,163. It also injects a contradiction that must withhold the total.

## Reproduce the development replay

From a checkout with the development dependencies installed run

```sh
python -m scripts.check_annual_screens
python -m pytest tests/test_annual_checks.py
python -m scripts.verify_online frontend/public/examples/apple.json frontend/public/examples/apple.certificate.json
```

The [frozen FY2024 E4 features](../research/e4_statistical_audit/replication/features.json.gz) have SHA-256 `62e2d3cc1c8fe6152ad6ea1aabd2a4a85863411368effb6aa8769d31ff599801`. On 2,000 records and six questions each, complete arithmetic answered 7,280 of 12,000 (60.67%). All 7,280 matched archived metrics at relative tolerance 1e-12. Bounds added 226 quick ratio and 316 free cash flow alerts for 7,822 answers (65.18%). Unresolved questions fell from 4,720 to 4,178. Of those still open, 786 provided a conditional threshold. This compares two ways of computing on the same historical inputs. The replay retains E4's historical debt definition and does not validate present-day SEC extraction.

A separate test hides one known amount at a time. The oracle is the original stored metric. A bound must contain that metric and give the right trigger. For open cases the test restores the hidden amount and compares it with the predicted crossing.

| Hidden amount | Eligible | Answered using a bound | Open with a crossing | Bound errors | Crossing errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| Inventory | 1,032 | 125 | 907 | 0 | 0 |
| Capital expenditure | 1,491 | 546 | 945 | 0 | 0 |

These are correlated development examples with artificial omissions. Debt bounds have constructed boundary and contradiction tests only. The replay does not measure default risk, model calibration, live error rates, or a reduction in company-level REVIEW or ABSTAIN decisions. A controlled two-filing test shows how independent prior-year verification moves one ABSTAIN to REVIEW. Assurance remains the only authority for the final action.
