# FinRiskBench · exposed development subset

Can an agent report the right amount **and** point to the right filing concept? This preview scores extraction, attribution and abstention. Run with standard Python from the repository root.

```sh
python research/finriskbench/bench.py tasks > tasks.json
python research/finriskbench/bench.py baseline > predictions.json
python research/finriskbench/bench.py score predictions.json
python research/finriskbench/bench.py manifest
python -m research.finriskbench.slices
```

Send only tasks to an agent. It must return one JSON object per ID in an array. Use {"id":"aapl-2021/revenue","answer":null} to abstain. Otherwise answer has four strings, value (decimal in base units), unit, accession and concept (local tag). Return the fiscal annual value for the indicated statement, report, label and line. The accession is given for retrieval. A correct echo does not prove retrieval. No network or FinRisk imports in the evaluator. Run bench.py only on bounded, trusted-size local files.

## Dataset card and leakage

[Manifest](manifest.json) binds the two historical inputs and counts. The 90 filings span 30 CIKs, 17 sector labels and FY2021–23. Select the 1,165 unambiguous presentation/numeric machine reconciliations from 1,620 entries. Exclude 446 missing presentation and 9 missing number rows. Coverage is conditional on that filter. No new human labels. Primary URLs and row locators are in tasks and the pinned source files. Use filing CIK, since the submitter prefix of an accession can differ.

Company assignment is SHA-256(CIK) modulo five, residue zero goes to company_probe. Time assignment is late from 2023. These are separate diagnostics. For a joint experiment use only development/early to develop and probe/late to evaluate, excluding both off-diagonal cells. No historic split is secret. The evaluator, baseline and reference are public and share source files. No independent generalization claims. [Slices](slices.json) group exposed machine discrepancies by fiscal year, reported sector, assets above/below the pooled median and count of missing numeric fields. No company inference from task-level counts.

## Scoring and review

Reject duplicate, missing or extra predictions. Report conditional value/unit error and conditional concept/accession mismatch separately. Zero issues returns null for both. Exact match does not resolve equivalence, restatement, scope or legitimate alternative concepts. Audit aliases, duration, currency, scaling, parent vs consolidated scope and presentation sign before labeling an error. For new references, two blinded reviewers record the statement, exact row, period, scope, accession and concept independently, then a third resolves disagreement. Freeze a new manifest without rewriting this one.

The baseline looks up existing corpus facts. Its single disagreement is [Ford 2023](https://www.sec.gov/Archives/edgar/data/37996/000003799624000009/f-20231231.htm). NetIncomeLoss 4,347 million is attributable to Ford. The consolidated ProfitLoss row is 4,329 million including −18 million noncontrolling interest. Both are reported. This is a scope mismatch against the requested row. A score of 1/1165 does not estimate a financial error probability.

The code inherits the repository license. SEC links identify public filings. This preview generates tasks from existing data locally and grants no new redistribution rights over issuer text. Confirm rights and access terms before republishing any corpus. No leaderboard, independent hidden test, RAG comparison, or real adaptive challenge yet. Report agent/build ID, retrieval cutoff, split, prompt digest, exclusions, issued/total, both error counts, costs, runtime and known exposure.

## Stale evidence challenge · separate exposed diagnostic

Run `python -m research.finriskbench.challenge tasks`. For each key return an object with that key and a supported field (true, false or null). Score the JSON array with `python -m research.finriskbench.challenge score predictions.json`. Run `python -m research.finriskbench.challenge baseline` for the accession-only control.

For successive available years of the same issuer and field, require equal concept and unit and changed amount. Each of 770 pairs contributes a genuine machine match, a previous amount under the correct accession, and a correct amount under a stale accession. All 2,310 judgments derive from exposed filings. The accession check issues on all and misses all 770 stale amounts. Generation is public, keys are reproducible, and grouping claims can leak the match by comparison. Send cases separately for diagnostics. These are planted errors, never add them to the count of human labels or independent tasks.
