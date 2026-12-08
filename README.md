<img align="right" src="docs/assets/finrisk-guardian-logo.png" width="96" height="96" alt="FinRisk Guardian">

# FinRisk v0.6.0

**Financial Decision Intelligence · branch preview**

FinRisk investigates public companies using SEC annual reports, selected quarterly balances and material filing notices. It compares cash flow, debt and earnings, shows which checks passed or triggered, and identifies missing evidence that could change the rating.

[Apple report](frontend/public/examples/apple.pdf) · [13 public examples](frontend/public/examples) · [Live site, v0.5](https://financial-risk-agent.vercel.app/) · [简体中文](README.zh-CN.md)

## Start an investigation

On an account-enabled deployment, create a username and password and save your recovery code. Open **Analyze**, choose OpenAI or DeepSeek, enter your own key and a ticker, company name or CIK. Review the financial drivers and scenarios, then download the PDF, CSV, JSON or certificate from your history. Public examples need no account or key.

The hosted preview currently serves public reports. Personal accounts await a working PostgreSQL connection. See the [setup guide](docs/ONLINE.md) and [validation record](V060_FINAL_PRODUCT_AUDIT.md).

## How to read a rating

The model reads selected disclosures. Python verifies quotations and computes ratios, check outcomes and scores. An observed score measures supported risk signals. The sensitivity range shows how missing inputs could change the result. Neither is a default probability. Workflow approval is assessed separately.

[Architecture](docs/V060_ARCHITECTURE.md) · [Paired company results](benchmarks/paired.csv) · [Private workspace](docs/WORKSPACE.md)

## Self-host and evaluate

Follow the [personal deployment guide](docs/SELF_HOST.md) to run Next.js, the Python gateway, PostgreSQL and HTTPS on one host. The [financial benchmark](benchmarks/README.md) includes every issuer and filing in the replay. All 109 issuers received provisional ratings. None of the original ten samples had a stable grade under all unresolved events.

## Reproduce and contribute

Run `python -m research.v050.core --check` to check the saved acquisition experiment. For the web interface, run `cd frontend`, `npm ci` and `npm run dev` with Node.js 22 or 24.

[Research guide](research/v050/README.md) · [Study index](research/EXPERIMENT_OVERVIEW.md) · [SDK](backend/finrisk/assurance/sdk.py) · [API](docs/API_REFERENCE.md) · [Containers](docs/CONTAINER_RELEASE.md) · [Migration](research/v050/MIGRATION_GUIDE.md)

[Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md) · [Apache 2.0](LICENSE) · [Version history](CHANGELOG.md)

<details>
<summary>Historical ranking studies and statistical audits</summary>

## Research results

### v0.4.1 retrospective development reference

v0.4.1 adds a reproducible research-only `StrongTabularReference-v1`. On the
**design-exposed**, selectively verified E4-S development subset (675 observations /
675 companies; 235 events and 440 non-events), the prespecified procedure mechanically selected `VO` + Histogram Gradient
Boosting. Its out-of-fold **retrospective-development** AUROC is **0.881789** and PR-AUC
is **0.828968**. These are not independent validation estimates. The score is
`UNCALIBRATED`, does not authorize decisions, and is not used by the production pipeline.

The corresponding observability diagnostic finds AUROC `0.872060` for values (`V`),
`0.835933` for observability only (`O`), `0.881789` for their explicit combination
(`VO`), and `0.676736` on the 154-row complete-case sensitivity subset (`CC`). CC contains
only 10 events, so its estimate is a small-subset sensitivity result and is not directly
comparable to the full-cohort estimates. Reporting availability therefore carries
retrospective predictive information here; it is not a causal finding or financial
severity. See the
[canonical results](research/strong_tabular_reference/artifacts/canonical_results.json),
[diagnostic report](research/strong_tabular_reference/OBSERVABILITY_DIAGNOSTIC.md), and
[v0.4.1 release notes](RELEASE_NOTES_v0.4.1.md).

All 2,000 E4-S source companies are mandatory future E5 exclusions. E5 remains
`BLOCKED / DRAFT_NOT_FROZEN`: no future cohort, prediction, outcome, or freeze identity exists.

The original E4 evidence comes from the locked v0.3.4 implementation and its explicitly
post-hoc audits. Its 674 verified outcomes are a different historical object from the
675-observation E4-S development subset above. Earlier pilot and v0.3.1 artifacts remain
available as historical audit records.

| E4 result | Value |
|---|---:|
| Frozen company-disjoint FY2024 cohort | 2,000 companies |
| Deterministically verified outcomes | 674 (235 events) |
| B0 ratios-only AUROC | 0.678 (95% CI 0.633–0.721) |
| B6 temporal-risk AUROC | 0.708 (95% CI 0.663–0.750) |
| Paired B6 − B0 ΔAUROC | +0.030 (95% CI +0.014 to +0.048) |

B6 improves over B0 on the deterministically verifiable E4 subset. The endpoint is
financial deterioration—not bankruptcy, default, credit loss or insolvency probability—and
verified coverage was 33.7% of the frozen cohort.

Later work narrows the interpretation:

- **E4-S statistical audit:** correctly specified paired tests support the same direction,
  but E4's published label-permutation p-value tests a different null than the equality
  claim attached to it. The audit re-execution is a ~94%-overlapping near-reproduction,
  not an independent sample.
- **E4-R robustness study:** on the 675-observation E4-S replication cohort, B6 reaches
  0.705 AUROC while the prespecified nonlinear tabular challenger reaches 0.885. Strong
  learned baselines outperform B6; a material share of their advantage reflects reporting
  and missingness structure, and the analysis remains post-hoc.
- **Agent and Hybrid results:** E4's fully paired comparison contained only five verified
  events, so incremental Agent/Hybrid value was not established. The post-hoc Codex
  comparator does not change that boundary.

All systems remain `UNCALIBRATED`. The research does not establish population-wide
performance, full-document Agent validity, calibrated probability, production fitness or
regulatory validity.

Start with the [Experiment Overview](research/EXPERIMENT_OVERVIEW.md) and
[Experiment Results](research/EXPERIMENT_RESULTS.md). Full methods and caveats are in the
[E4 validation report](research/e4/public/VALIDATION_REPORT.md),
[E4-S audit](research/e4_statistical_audit/AUDIT_REPORT.md),
[E4-R final report](research/e4r_automated_robustness/FINAL_REPORT.md), and
[research limitations](research/limitations.md).

<details>
<summary>Generated E4-S and E4-R audit detail</summary>

The concise snapshot above is the recommended first read. The block below remains tied to
the checked-in research artifacts so the repository's render-replay checks can detect
statistical drift.

### E4-S statistical audit

Status `POST_E4_STATISTICAL_AUDIT`. E4-S re-tests E4's primary inference under a correctly specified paired test and re-executes the frozen pipeline from public inputs. It modifies nothing under `research/e4/`: a SHA-256 manifest of every published E4 artifact, enforced in the test suite, proves it.

E4's per-observation rows were never published, so the audit re-ran the frozen v0.3.4 pipeline with an empty 270-CIK exclusion (a documented deviation) and publishes its own cohort, predictions and paired rows. That cohort is **675 observations / 235 events**, **~94% overlapping** with E4's 674 (47 of 50 sampled E4-B companies are present in the replication cohort): a near-reproduction, not an independent sample.

| Method | Null it actually tests | ΔAUROC | 95% interval | p |
|---|---|---:|---|---:|
| E4 frozen label permutation (2,000 replicates) | `H0_independence` | +0.0303 | — | 0.0005 (attainable floor) |
| paired DeLong (the prespecified target) | `H0_equality` | +0.0264 | [+0.0101, +0.0426] | 0.00144 |
| cluster BCa bootstrap (20,000 replicates) | `H0_equality` | +0.0264 | [+0.0111, +0.0438] | — |
| score-swap randomization (20,000 replicates) | `H0_exch` | +0.0264 | — | 0.00450 |

Verdict `CONSISTENT_SUPPORT`: every test that targets the equality hypothesis rejects in the same direction with the same point estimate. Two findings travel with it and must be reported together:

- **E4's published p-value is not a test of the hypothesis E4 states.** It shuffles labels while holding each `(B0, B6)` pair fixed, so its reference distribution is that of ΔAUROC under `H0_independence` — the outcome is independent of *both* scores. Rejecting it shows at least one score carries signal; it does not show B6 carries more than B0. The value is also exactly `1/2001`, the attainable floor at 2,000 permutations.
- **At E4's design point the procedure is nonetheless close to nominal.** Measured size 0.025 against a nominal 0.05 (0.025 for DeLong), and power 0.930 against DeLong's 0.935. E4's numbers are unaffected; only its justification changes. The simulation is Monte-Carlo with 200 replicates, so rates are resolved to roughly ±0.03.

Canonical detail: [E4-S audit report](research/e4_statistical_audit/AUDIT_REPORT.md), [method cross-check](research/e4_statistical_audit/inference_crosscheck.json) and the [replication packet](research/e4_statistical_audit/replication/README.md).

### E4-R automated robustness and competitive baselines

`research/e4r_automated_robustness/` is a **`POST_HOC_AUTOMATED_ROBUSTNESS`** retrospective study run on E4-S's published replication packet. It **does not modify E4**, **does not create confirmatory evidence**, **does not replace E5**, and evaluates robustness and competitive baselines only. Its configuration is frozen before the run and the pipeline aborts if the hash moves.

On the same 675 / 235 cohort, eleven nested-CV baselines (5×5 company-level stratified folds, preprocessing fitted inside the fold) and seven B6 ablations:

| Scorer | Out-of-fold AUROC | PR-AUC |
|---|---:|---:|
| B0 (frozen heuristic) | 0.679 | 0.541 |
| B6 (frozen heuristic) | 0.705 | 0.581 |
| Logistic, static only | 0.827 | 0.769 |
| Logistic, temporal only | 0.805 | 0.717 |
| Logistic, static + temporal (prespecified linear challenger) | 0.819 | 0.754 |
| Gradient boosting, temporal only | 0.863 | 0.776 |
| Gradient boosting, static + temporal (prespecified nonlinear challenger) | 0.885 | 0.839 |

P1 `B6 − B0` reproduces: ΔAUROC **+0.0264**, paired DeLong p = 0.00144, Holm-adjusted p = 0.00144, 20,000-replicate BCa **[+0.0109, +0.0434]**. P2 `logistic_F2 − B6` is **+0.1136** (Holm p = 1.2e-05) and P3 `hist_gb_F2 − B6` is **+0.1797** (Holm p = <1e-15 (underflow)).

Three pre-registered interpretation cases fire:

- **Case B** — B6's hand-designed aggregation is not competitive with a learned nonlinear tabular baseline.
- **Case D** — E4's gain depends materially on the temporal block. This is a *structural* result: `B6_no_temporal = 0.75 × B0` is a strictly increasing map of B0, so its AUROC equals B0's exactly and all B6 − B0 ranking separation is mechanically introduced through the temporal component. It is not a causal finding, and the gain is not concentrated in one term — removing `cash_growth` slightly *improves* AUROC.
- **Case F** — the aggregate improvement is not uniformly robust across the population, though only as a marker: `Transportation_Utilities`'s −0.005 point estimate has an interval containing zero.

A **post-hoc hardening pass** ([EXTENSION_PROTOCOL.md](research/e4r_automated_robustness/EXTENSION_PROTOCOL.md)) then closed four gaps a reviewer would be right to push on. It cannot upgrade any statement, and `experiment_config.json` was not touched.

- **A material share of the learned-model advantage is reporting structure.** Removing the imputer's missing-value indicators costs the logistic **−0.1599** AUROC (95% BCa [−0.2090, −0.1102]) and the boosting model **−0.0258** ([−0.0403, −0.0135]). A model given **only** the nine presence/absence flags — no financial value at all — reaches **0.835** (boosting) and **0.829** (logistic), i.e. above B6's 0.705. This is **not** called leakage: nothing shows an indicator carries outcome-side information, and the timestamp checks pass. Strict complete-case leaves 154 observations and 10 events and is reported as `NOT_ESTIMABLE` rather than estimated.
- **Temporal features add little once a strong static nonlinear learner is used.** `hist_gb_F0` (static only) reaches 0.880 against `hist_gb_F2`'s 0.885: Δ **+0.0056**, paired DeLong p = 0.39, BCa [−0.0069, +0.0187]. The superseded `F1 → F2` comparison could not answer this because `hist_gb_F0` did not exist.
- **The shuffled-temporal control is now genuinely paired** (one shared configuration; the original arm's folds asserted equal to the frozen run's). Shuffling costs the boosting model a median +0.0123 AUROC with 0 of 100 replicates reaching the original; the logistic moves +0.0013 with P(drop>0) = 0.605. The superseded 0.8741-versus-0.8851 discrepancy is explained as an inner-grid difference and retained as an audit note rather than deleted.
- **Sector heterogeneity is not established.** No gated sector has an interval-supported negative effect, and a 2,000-replicate permutation test does not reject a common effect (p = 0.25, I² = 0.10); the gated sectors cover 83.0% of the cohort.
- **Interval honesty.** The reported DeLong and bootstrap intervals condition on the realized out-of-fold predictions and do not integrate training-procedure uncertainty; repeated 5×5 nested CV measures that omitted component at sd ≈ 0.0039 (boosting) and 0.0059 (logistic), and it does not enter any primary comparison.

Reproduce with `python research/e4r_automated_robustness/verify_e4r.py`. Full protocol, artifacts and the generated report are in [the study directory](research/e4r_automated_robustness/README.md) and [FINAL_REPORT.md](research/e4r_automated_robustness/FINAL_REPORT.md).

### Robustness and data integrity

The canonical integrity, selection-bias and source-concordance results remain in the
[cross-study results](research/EXPERIMENT_RESULTS.md) and
[E4 post-completion audit](research/e4_posthoc/AUDIT_REPORT.md).

</details>

## Project maturity

The historical ranking studies do not measure authorization risk. See the [current evidence register](research/v050/CORE_CLOSURE_MATRIX.md).

</details>
