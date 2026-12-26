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

## Annual decision

The count includes alerts. A 6/6 can still warrant review. On the annual route only, [admission](../backend/finrisk/annual_decision.py) checks reported amounts, rule agreement, conflicts, evidence coverage, reference availability and the original proposal. Only a previously unscored case with no alerts or a fully supported PASS proposal with low or medium rule signals can gain paths. A model flag, a suppressed family, an unresolved check or an existing REVIEW or FLAG cannot be cleared by adding paths.

Verified non-triggers support the configured base of 10 in covered dimensions. Other dimensions remain missing. The maximum score and adverse contributions survive. Removing one source removes every dependent path. For admitted annual cases the retained rule increments are summed once per dimension before fusion. This measures sensitivity of the proposal to a source deletion. It cannot detect shared filing errors. The Assurance engine still controls the final result. PASS applies only to this filing screen. Automated credit decisions remain disabled.

| Archived filing | Answered | Triggered across all rules | Score | Final screen | Largest change on single-source removal |
| --- | ---: | ---: | ---: | --- | ---: |
| Apple 2026 | 6 | 1 | 19 | PASS | 9 |
| Microsoft 2026 | 6 | 3 | 37 | PASS | 18 |
| Home Depot 2026 | 5 | 6 | 53 | REVIEW | Legacy trace |
| JPMorgan 2025 | 6 | 2 | 19 | REVIEW | Capital matched, six-rule reference unavailable |

For Microsoft the separate short balance is absent in the archive. Assuming short borrowings are a nonnegative component of current liabilities, (term debt + current liabilities) / assets bounds book debt from above. It double counts any current maturities. The screen can clear at or below 50% without publishing an exact debt ratio. A dispute blocks this inference. The other five corporate checks require exact evidence for admission. The [paired tests](../tests/test_annual_authority.py) use the same inputs with and without annual admission. The Microsoft and JPMorgan inputs are drawn from [archived Inline XBRL facts](https://github.com/siqiwang0712-commits/financial-risk-agent/tree/58a5750e7f4b8a37cdeef36fa24a3661d8654ea2/frontend/public/examples). These are demonstrations selected during development.

### Reference coverage

The [public panel](../research/annual_panel/README.md) replaces the two usable divisions of the FY2024 development reference. Choose the latest original 10-K per CIK filed July 2022 through June 2025 and keep at least one usable ratio. The 4,850 issuers span eight broad SIC divisions. Each ratio requires a positive denominator. Remove the focal issuer, compute a median and empirical midrank with half weight for ties, and display a distribution only for n ≥ 10. All four ratios need at least 80 values each before an applicability check can support a screen. Apply only to filings after 2025-06-30 through 2027-06-30. No fallback to pooled industries. The legacy builder and FY2024 values remain available for previous downloads.

| Division before issuer exclusion | Issuers | Current | Quick | Operating margin | Operating cash / earnings |
| --- | ---: | ---: | ---: | ---: | ---: |
| Manufacturing | 2,466 | 2,448 | 1,619 | 1,701 | 780 |
| Services | 1,203 | 1,169 | 275 | 972 | 433 |
| Retail | 279 | 275 | 219 | 232 | 143 |
| Transportation and utilities | 383 | 379 | 140 | 291 | 227 |
| Mining | 282 | 279 | 94 | 159 | 130 |
| Wholesale | 134 | 132 | 108 | 108 | 79 |
| Construction | 63 | 42 | 20 | 38 | 45 |
| Agriculture | 40 | 40 | 30 | 29 | 11 |

Five divisions meet the floor across all four ratios. Wholesale, construction and agriculture remain descriptive only. For n usable values, use the k-th smallest and k-th largest, k = max(1, floor((n+1) × 0.05 / 8)). Any excursion blocks a pass. The floor, vintage limit and rank envelope are development choices. Broad sectors and selective reporting limit comparability. This descriptive check has no calibrated error guarantee.

### Banks

[Bank diagnostics](../backend/finrisk/banking.py) cover SIC 6021, 6022, 6029, 6035, 6036 and 6712. A check requires verified USD inputs in the same 10-K, including a comparative column for changes. Alerts cover net loans above deposits, shrinking deposits or net interest income, negative return on average opening and closing assets, a falling book equity ratio and a falling loan allowance share. The last denominator is net loans plus the loan allowance. Changes in shares use percentage points. A decline can reflect mix changes. The interactive deposit scenario fixes net loans. The annual calculations cannot infer regulatory measures. Banks never borrow the corporate reference. Fully verified negative findings can support a proposal even without sufficient peers. Assurance then requires review for missing comparability.

[Regulatory context](../backend/finrisk/regulatory.py) uses the [FFIEC holding company files](https://www.ffiec.gov/npw/FinancialReport/FinancialDataDownload) and the [FR Y-9C reporting form](https://www.federalreserve.gov/apps/reportingforms/Report/Index/FR_Y-9C). Keep complete ratios, unique nonzero parent tax identifiers and a unique same-period SEC match. Compare BHCK2170 in thousands of dollars to consolidated SEC assets within USD 500,000. At serving time check the CIK, accession, fiscal year-end and verified assets again. The prior comparison uses the same RSSD. Each cross-section excludes that parent.

| Year-end | Usable parents | SEC matches |
| --- | ---: | ---: |
| 2024 | 343 | 151 |
| 2025 | 339 | 138 |

BHCAP793, BHCA7206, BHCA7205 and BHCA7204 supply CET1, Tier 1, total capital and Tier 1 leverage ratios respectively. Values are reported in percent. For JPMorgan in 2025 the reported CET1 is 14.5567%, down 1.1201 percentage points. The median among the other 338 is 12.4363%. This is a snapshot of matched parents and their reporting peers. Subsidiary call reports, liquidity coverage, institution-specific buffers and compliance judgments are outside this comparison.

### Calibration boundary

With the research dependencies installed, run the following commands separately.

```sh
python -m scripts.annual_calibration --development
python -m scripts.annual_calibration --independent
python -m pytest tests/test_annual_authority.py
```

The [2026 historical ranking study](../research/annual_panel/README.md) separately holds out issuers and filing windows and reproduces the old score on the same 248 rows. It leaves independent calibration blocked.

The [development result](../research/v050/annual_calibration_development.json) uses E4 numeric scores and verified 12-month financial deterioration labels. Unique issuers are split by filing date on 2025-03-01. Of 1,003 early and 997 later records, 417 and 258 had labels. Only 355 and 248 also had scores. Their event fractions were 90/355 and 139/248. Missing labels and scores stay excluded. Windows overlap and these issuers were exposed during development.

Fit one nonnegative logistic slope on (score − 50)/25 with a unit ridge penalty and free intercept. Clip at 1e-6 and 1 − 1e-6. Require at least 100 scored and labeled rows and 30 of each class per partition. These are candidate engineering floors. Later Brier was 0.3315 against 0.3406 for the early prevalence. The paired difference interval was [−0.0134, −0.0047] using 2,000 issuer resamples conditional on the fitted parameters. Raw AUC was 0.5722 and ten-bin ECE was 0.2960. The marked prevalence shift and calibration error rule out a probability claim.

Independent replay exits 2 while blocked. It requires the original 270-company hash, an approved design and E5 manifests through adjudication. Candidate artifact roles are annual_design at protocol, annual_partitions at cohort freeze, annual_scores at prediction freeze, annual_calibration_labels and annual_validation_labels at outcome unlock and annual_frozen_fit at adjudication. The runner checks historical exclusions, issuer uniqueness, mature disjoint windows, prediction coverage, label timing and equality with the pinned fit before evaluating validation labels. Access separation and parameter freeze before validation require independent study governance. This branch neither freezes E5 nor publishes any fitted probabilities.

## Reconciled liability ceiling

For new nonfinancial SEC reports, a still-open SOL_002 check can exclude a breach under the carrying-value definition of debt. The same document, period and verified consolidated USD evidence must support positive assets, nonnegative current liabilities no larger than total liabilities, and assets exactly equal to total liabilities plus equity. The entire liability ratio must be strictly below 50% with a numerical margin. A disputed balance, inconsistent borrowing components, a standalone long-term amount or a missing verification blocks this path. The point debt ratio remains unavailable. Every other admission and assurance requirement continues to apply. The proof version travels with the report. [Paired evidence and limitations](../research/annual_panel/FOLLOWUP.md) cover the 43 selected filings.
