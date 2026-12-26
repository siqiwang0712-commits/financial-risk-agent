# Outcome coverage when analysts rank first

[130-issuer disagreement audit](REVIEW.md) · [Source study](README.md) · [Script](selection.py) · [Machine-readable results](selection.json)

**Review decisions require the full candidate list.** The retrospective model discriminates among the 267 issuers whose outcomes were verified. Verification status is unavailable at the point of review. Here we instead order all 823 test issuers before inspecting their labels. The difference matters most near the top of the queue.

This is a post-hoc analysis of the existing locked predictions. No relabeling, fine tuning, calibration or new validation cohort took place. The endpoint remains the original composite accounting deterioration within twelve months. Neither screening authority nor the prospective E5 protocol changes.

## How much is known at each rank?

Order descending by the original numeric margin or logistic score, retaining the locked file order for ties. Split at multiples of ceil(823 / 5). These are positions within the test set. The product's displayed percentiles use historical training observations as their reference.

| Ranks | Trees, verified | Logistic, verified | Trees, confirmed events | Trees, insufficient data | Trees, ambiguous |
|---|---:|---:|---:|---:|---:|
| 1–165 | 16/165 (9.7%) | 20/165 (12.1%) | 16 | 82 | 67 |
| 166–330 | 29/165 (17.6%) | 31/165 (18.8%) | 26 | 87 | 49 |
| 331–495 | 54/165 (32.7%) | 55/165 (33.3%) | 32 | 62 | 49 |
| 496–660 | 67/165 (40.6%) | 80/165 (48.5%) | 19 | 62 | 36 |
| 661–823 | 101/163 (62.0%) | 81/163 (49.7%) | 11 | 43 | 19 |

For trees, the highest and lowest groups differ in coverage by 52.3 percentage points. This pattern also appears for logistic regression. The association does not identify a cause. Filtering to known outcomes first yields 48 events among the highest 54 tree scores, but 149 of the first 165 names on the operational list have unknown outcomes. Treating all 149 as negative would report only a lower bound. Using the 16 known outcomes alone as a measure of the queue's precision would ignore selection.

Verification also varies across filing dates. We observe 50/159 in 2024 H2, 214/642 in 2025 H1 and 3/22 in July–September 2025. The last stratum is small and covers only one quarter. The published rows cannot establish whether incomplete follow-up arose from filing timing, delisting, extraction gaps or another cause.

## What can a fixed review budget establish?

The budgets below were chosen after seeing the historical data. All counts concern issuers, one observation per issuer. Positive differences favor trees.

| Budget | Trees known events / unknown | Logistic known events / unknown | Shared names | Possible event count difference, trees minus logistic |
|---|---:|---:|---:|---:|
| 20 | 4 / 16 | 1 / 19 | 0 | −16 to +19 |
| 50 | 5 / 45 | 4 / 46 | 4 | −41 to +42 |
| 100 | 10 / 90 | 9 / 91 | 29 | −64 to +65 |
| 165 | 16 / 149 | 18 / 145 | 90 | −65 to +65 |

Let H be the observed events inside K, U the unknowns inside, V the unknowns outside and E all observed events. Under arbitrary binary assignment of the missing outcomes, the sharp precision interval is [H/K, (H+U)/K]. The corresponding recall interval is [H/(E+V), (H+U)/(E+U)]. For trees at K=165 these are 9.7–100% and 3.1–65.2%. These extremes describe identification under missing labels. They do not quantify sampling uncertainty.

For the paired comparison, cancel shared issuers, including unknown outcomes. Starting from the difference in known event counts, subtract all unknowns unique to logistic for the lower bound and add all unknowns unique to trees for the upper bound. These bounds straddle zero at every tested budget. The observed data cannot establish which queue catches more events.

## Next adjudication study

1. Freeze the budget, outcome definitions and sampling protocol before opening more filings. Keep the two unknown statuses distinct.
2. Within each queue's intersection, differences and complement, draw stratified samples by availability and filing half-year. Record inclusion probabilities. Oversampling disagreements can narrow paired bounds, while a sample outside both lists is needed for recall.
3. Blind reviewers to model identity and scores. Use two independent reviewers, document disagreements, retain unresolved cases and record minutes per adjudication. Preserve the original contemporaneous cutoff. Study extended follow-up as a separate endpoint.
4. Report design-weighted yields with uncertainty and updated missing-outcome bounds. Keep these retrospective results separate from prospective calibration.

## Reproduce

Run from the project root. The standalone script uses the Python standard library. It checks the two archive digests, joins partition, CIK and accession in locked order, checks issuer uniqueness and excludes calibration rows. The first command only prints results. The second refreshes both summaries. The tests also enumerate all binary completions of a small paired example.

```sh
python -m research.annual_panel.selection
python -m research.annual_panel.selection --write
python -m pytest tests/test_annual_selection.py
```
