# Twelve-month financial deterioration ranking

[Post-hoc full holdout analysis](SELECTION.md) compares review budgets before filtering to known outcomes.

A fixed, historical experiment on public filings. The unit of the test is one issuer. The target is the repository's five-component composite. A high rank suggests where to look first. It carries no credit, regulatory or investment authority.

[Design before fitting](https://github.com/siqiwang0712-commits/financial-risk-agent/commit/aece212f5d7c4628690c753d506b5963bdc28cc9) · [Prediction snapshot before evaluation](https://github.com/siqiwang0712-commits/financial-risk-agent/commit/328b049b76ec2f04d0f9038cc587b6083b5c3a27) · [Results](results.json) · [Predictions](predictions.csv.gz) · [Labels and outcome accessions](labels.csv.gz)

These commits record the order of work. All archives were already public and accessible. The same development process could access the source data. This is a retrospective replication with issuer and time separation, outside [prospective E5](../e5/STUDY_PROTOCOL_DRAFT.md).

## Sampling and endpoint

Use original SEC 10-Ks with a SIC outside 6000–6999, positive assets, signed net income and operating cash flow. Group by zero-padded CIK, exclude the entire 2,000-issuer E4-S file and assign fixed hash buckets before inspecting outcomes. Calibration and test each take the first eligible filing per issuer. No overlap of issuers or outcome windows between partitions.

| Filing dates | Buckets | Eligible | Verified | Events | Use |
| --- | --- | ---: | ---: | ---: | --- |
| Jan 2019 – Dec 2021 | 0–44 | 3,659 | 1,220 | 552 | Fit, 786 labeled issuers out of 1,522 |
| Jan – Jun 2023 | 45–59 | 333 | 92 | 40 | Calibration withheld |
| Jul 2024 – Sep 2025 | 60–99 | 823 | 267 | 104 | Locked evaluation |

[Outcome code](../../backend/finrisk/sec_bulk.py) requires the next fiscal-year filing to become available within twelve calendar months of the cutoff. At least two of five conditions establish deterioration. They are a revenue decline of at least 10%, positive earnings becoming nonpositive, an operating cash flow decline of at least 25% or a turn negative, a debt-to-assets increase of at least 10 percentage points, and negative free cash flow in both of the first two subsequent reports. The cash-flow convention uses reported durations, which can include cumulative periods. The components are correlated and share accounting inputs with the predictors. A negative requires fewer than two possible triggers even if all unknowns were adverse. Retain uncertainty in every other case. Archives end at 2026 Q3. The endpoint measures accounting deterioration, distinct from default or loss severity.

## Comparisons

| Paired sample | n / events | Comparator AUROC | Trees AUROC [95% CI] | Paired gain [95% CI] | Trees AP |
| --- | ---: | ---: | ---: | ---: | ---: |
| Verified holdout | 267 / 104 | Logistic 0.8156 | 0.8674 [0.8224, 0.9116] | +0.0518 [0.0168, 0.0894] | 0.8325 |
| With rule scores | 236 / 100 | Rules 0.6145 | 0.8595 [0.8102, 0.9033] | +0.2450 [0.1674, 0.3199] | 0.8415 |
| All five components observed | 89 / 18 | Logistic 0.7027 | 0.7981 [0.6861, 0.8942] | +0.0955 [−0.0087, 0.2158] | 0.4821 |
| Exposed E4-S late replay | 248 / 139 | Rules 0.5722 | 0.8464 [0.7903, 0.8937] | +0.2742 [0.1944, 0.3576] | 0.8595 |

The first comparison isolates the additional value of nonlinear splits over logistic regression on the same features. The second compares the complete new method to the original proposal score where both exist. The E4-S replay uses the earlier March 2025 date split, historical definitions and known labels. Other E4 research estimators and out-of-fold results use different cohorts. This table cannot establish superiority over those estimators. AP is average precision. Intervals use 2,000 paired issuer bootstrap resamples, conditional on the fitted models and observable labels. No multiplicity adjustment. Top quintiles round up with stable input-order ties. In the 267 verified cases the highest 54 included 48 events versus 46 with the logistic model.

**Selection is the main remaining uncertainty.** Only 267/823 (32.4%) had determinate labels. Another 336 lacked usable follow-up and 220 had ambiguous conditions. Missingness can depend on filing timing, performance and which components are reported. The 89 complete cases have a much lower event share and the paired interval includes zero. In an additional post-hoc sensitivity calculation, assigning all missing outcomes arbitrarily gives a full-cohort AUROC range of 0.2753 to 0.9640. For each possible count of missing positives, assign them to the lowest or highest missing midranks and evaluate the rank-sum formula. These are extreme binary completions, outside the confidence analysis. The results support prioritization research on observed cases only.

## Model and safeguards

- [Features and portable inference](../../backend/finrisk/outlook.py) use 14 financial quantities, their year-over-year changes and sales growth. Scale signed flows by positive assets or sales. Missing entries take training medians. Inputs exclude issuer IDs, filing dates, outcome availability and analyst commentary.
- Fit 120 depth-two gradient-boosted trees with log loss and a standardized logistic comparator. Training uses only archives through 2022 Q4. Export numeric JSON and verify every calibration and test margin against the original estimator at absolute tolerance 1e-12. Serving needs only Python's standard library for tree traversal.
- The display reports the empirical midrank against 1,220 training observations. Path differences relative to tree roots explain movement of the raw margin. Contributions are model-dependent and noncausal. The screen lists the leading observed factors and omits imputed factors from this list. SEC bulk extraction and online Inline XBRL reconciliation may differ. No live predictive accuracy is inferred.
- Only 92 calibration labels met the endpoint definition. The existing minimum is 100 with at least 30 in each class. Keep probabilities disabled. Human review and assurance use separate evidence. The historical protocol cannot recover the original 270-issuer exclusion list, provide prospective isolation or substitute for an approved E5 freeze. The [E5 replay](../../scripts/annual_calibration.py) now also excludes all panel candidates, the packaged peer issuers and matched bank parents.

## Reproduce

The [SEC Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) supply 31 quarterly archives from 2019 Q1 to 2026 Q3. [FFIEC NIC](https://www.ffiec.gov/npw/FinancialReport/FinancialDataDownload) supplies the two year-end holding company snapshots. [Source hashes](sources.json) pin the exact downloads. [Derived hashes](derived.json) cover the decompressed JSON lines. Revisions halt the replay. Use a fresh directory with space for about 3 GB of downloads. Provide your organization and monitored address in the SEC user agent.

Run from the repository root. For a quick offline check, the first test command only needs installed research and test dependencies. The following reference environment uses Python 3.12.16 on Linux. Keep it separate from the application CI lock. Numerical libraries and gzip versions can affect byte identity across environments.

```sh
python -m pip install -e '.[dev,research]' numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0
python -m pytest tests/test_annual_panel.py
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export SEC_USER_AGENT="Your organization contact@example.org"
D="$(mktemp -d)"
python -m research.annual_panel.fetch "$D"
python -m research.annual_panel.extract "$D"/20*.zip
python -m research.annual_panel.study "$D"
cmp "$D/outlook.json" backend/finrisk/outlook.json
cmp "$D/training_ciks.txt" research/annual_panel/training_ciks.txt
cmp "$D/predictions.csv.gz" research/annual_panel/predictions.csv.gz
python -m research.annual_panel.evaluate "$D" > "$D/results.json"
cmp "$D/results.json" research/annual_panel/results.json
cmp "$D/labels.csv.gz" research/annual_panel/labels.csv.gz
python -m research.annual_panel.references "$D"
cmp "$D/peers.json.gz" backend/finrisk/peers.json.gz
cmp "$D/regulatory.json.gz" backend/finrisk/regulatory.json.gz
```

Evaluation reads the committed prediction file after its SHA-256 check. The output directory receives candidates only. [Runtime boundaries](../../docs/ANNUAL_ARCHITECTURE.md) and [industry coverage](../../docs/ANNUAL_CHECKS.md#reference-coverage) describe promotion and limitations.
