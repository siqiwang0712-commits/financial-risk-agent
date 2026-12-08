# FinRisk v0.6.0 — Financial Decision Intelligence

8 December 2026 · **RELEASE BLOCKED**

The accepted production revision remains v0.5.0, c5440370afead26a923321f130b456342194133a, deployment dpl_CJ8mno1Z3enaAuBdpobFMp9Gsqif. There is no release commit, tag or production promotion. The starting branch revision was e845e83. The [tested application](https://github.com/siqiwang0712-commits/financial-risk-agent/commit/6977c10d6be8318f7733e5a7c0bbc328f349934a) pins the Python engine at da22b2e632601ab69f0e91d762b126d0f66ce323. [Protected Preview](https://financial-risk-agent-lo7k5x1hs-siqiwang0712.vercel.app/examples) dpl_CmN6rxFevj8DEYGWRNzyVSzRNDRV reported runtime 0.6.0. Later benchmark and documentation commits retain this application and backend pin. Check [branch CI](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/workflows/ci.yml?query=branch%3Apreview%2Fv0.6-decision-intelligence) for the current run.

## Financial results

[All 109 replays](benchmarks/paired.csv) use the same annual accessions as the previous panel, including the historic Exxon Mobil issuer 34088. In the v0.5 workflow 71 needed review and 38 abstained. The starting v0.6 branch rated 92. Workflow authorization and financial ratings measure different outcomes.

| Development measurement | Result | Interpretation |
| --- | --- | --- |
| Observed ratings | 109/109, 13 profiles | 28 very low, 38 low, 41 moderate, 2 high, 0 critical |
| Matched statement amounts | 4,478/4,494 (99.64%) | Internal SEC reconciliation. Prior snapshot 4,276/4,360. The same matching rule now also covers recovered comparative columns. |
| Independent publication check | [22/22 amounts](benchmarks/issuer_check.json) | Two years of Apple earnings statements. Same issuer, separate publication, no independent human labels. |
| Stable grades | 0/109 and 0/10 original examples | Fails 80% sample target. All ten remain PARTIAL. Spirit is stable among the three added examples. |
| Domain coverage | 8 banks and 9 insurers rated | All banks scored very low. Six insurers scored very low and three low. This concentration warrants validation. No regulatory solvency conclusion. |
| Follow-up documents | 105 quarterly updates | Point-in-time balance checks and selected text. No annualization of year-to-date cash flows. |
| Timing | 1.394 s mean | Cached engine under three-worker replay. Excludes network, model calls and PDF rendering. |
| Paid inference, predictive accuracy and calibration | Unmeasured | No authorized fresh credentials, prospective labels or external financial reviewer. |

American Airlines scored 60.0 and Lucid 65.0. Apple stayed at 20.9–85 and Alphabet at 0–85. The unmodified audit opinion can clear one audit check. It cannot establish that going-concern doubt, bankruptcy or default is absent. Missing catastrophe evidence retains its impact. The upper bound is conservative and can include jointly infeasible combinations. Neither score nor stability is a probability.

## Investigation value and error analysis

The [first pass](benchmarks/first_pass.csv) left Citi unrated and showed no static/adaptive difference. Two reported precision levels for assets agreed after checking rounding. The revised acquisition proxy evaluates the directions supported by actual candidate records. Both changes were developed on this panel.

| Verification policy | Units | Completed checks | Mean interval width | Rating differences from higher budget |
| --- | ---: | ---: | ---: | ---: |
| Initial | 0 | 2,797 | 56.72 | 1 |
| Static, one unit per company | 108 | 2,902 | 56.16 | 1 |
| Adaptive, same cap | 108 | 2,905 | 56.31 | 0 |
| Higher budget | 195 | 2,989 | 56.03 | 0 |

Adaptive verification recovered Amazon’s quarter-end liquidity signal at one unit. It completed three additional checks but had a wider mean interval than static. There is no consistent superiority claim. High budget is a reference only. Replacing sector logic with generic rules changed 12 labels. Admitting unverified figures changed one. Costs are verification units. Retrieval, paragraph selection and paid inference are separate.

[Development event replay](benchmarks/events.csv) detected the 1.03 notices of Spirit, Hertz and Bed Bath & Beyond. The first pass missed Plug Power’s quarterly going-concern disclosure. Targeted quarterly text verification recovered it. [Locked replay](benchmarks/locked_results.csv) after engine freeze identified all three filed notices for WeWork, Yellow and Lordstown, with none in the three controls. All six bankruptcy cases excluded the notice one day before filing. These are purposive, known-event checks on SEC item identifiers. They do not measure advance warning, fraudulent reporting, or broad default recall. No model tuning followed locked evaluation.

## Release checks

| Gate | Evidence and remaining boundary |
| --- | --- |
| Rating and confidence | Locally verified three-valued composition and score monotonicity. Strict stability target failed. |
| Evidence | Precision, accession-bound EX-13, local conflicts, as-of filtering and tamper rejection tested. Sixteen amounts unmatched. |
| Dynamic research | Implemented candidate ranking, admission and reassessment with explicit stop records. The adaptive budget covers candidate checks over fetched documents. |
| Industry | Implemented deposit, interest, allowance, premium, claims and income screens. CET1, full regulatory capital, reserve adequacy, FFO and peer rankings are not supported. |
| Recommendations | Company and period values, rule references, comparisons and suggested investigation appear in the sealed reports. |
| Stress | Deterministic funding, operating, cash flow, repricing, deposit and claims shocks. No calibrated transmission model. |
| Accounts | Local PostgreSQL migration and two concurrent real SEC analyses passed. Logout, login, persisted reports, recovery, password change, export and deletion tested. |
| Providers | Invalid credentials preserved calculations. Valid OpenAI and DeepSeek reviews, cost, billing and direct-model comparison blocked. |
| Reports | 13 bundles checked against JSON, PDF, CSV and certificates. No horizontal text overflow in rendered PDF bounds. |
| Isolation | Owner-filtered reads, cancellation and deletion denied across users. Origin and session tests passed. No third-party penetration test. |
| Private hosting | [Personal Compose CI](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/runs/47974571646) passed HTTPS signup, PostgreSQL and gateway restart, restored watchlist and deletion. Offsite disaster recovery was not exercised. |
| Historical research | Local v0.6 verifier, frozen E4 and derived diagnostics, v0.5 replay and identity checks passed. E5 remains unfrozen. |
| Engineering | 1,022 Python tests passed at 90.41% coverage plus four separately executed slow tests. Ruff, frontend lint, TypeScript, 44 frontend tests and Next production build passed. CI runs both Python 3.11 and 3.12. |
| Preview | On [292c845 Preview](https://financial-risk-agent-hrsjm7o0s-siqiwang0712.vercel.app/examples), Chromium opened all 13 reports at 390 px. At 768 and 1440 px no page overflow appeared. Desktop downloads matched all 52 files (CSV line endings normalized). Account submission failed and the session endpoint returned 503 postgres-config. The online endpoint returned 200 and runtime 0.6.0. |
| Production | v0.5 unchanged. No release authorization. |

Run [the quantitative gate](scripts/assess_release.py) with `python -m scripts.assess_release`. It exits unsuccessfully on the stability target. This table also requires operational evidence before any promotion.

The Preview has a signing secret, no dedicated accounts URL and no usable postgres:// or postgresql:// fallback. The failure precedes TLS and migrations. Set FINRISK_ACCOUNTS_DATABASE_URL on this preview branch to a direct TLS PostgreSQL database with schema creation privileges, redeploy and verify two users. Test fresh provider credentials through the form only. Recheck billing and cancellation. Further evidence and independent event validation remain necessary even after configuration.

[Architecture and historical compatibility](docs/V060_ARCHITECTURE.md) · [Replay](benchmarks/README.md) · [Self-hosting](docs/SELF_HOST.md)
