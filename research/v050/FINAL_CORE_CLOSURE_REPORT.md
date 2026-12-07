# FinRisk · Core scientific closure review

**Level 1 · v0.5 Research Preview · RESEARCH_ONLY.** Starting tree 350c96d. The [closure matrix](CORE_CLOSURE_MATRIX.md) tracks all 17 issues. The formal product remains v0.4.2 under the existing heuristic policy and certificate schema. No release, merge, external endorsement or study freeze is implied.

## What changed

[Paired cost theorem](CORE_THEORY.md) · PROVED_WITHIN_MODEL. An additional reading can preserve full-coverage Bayes error while changing the cost of safe selective issue from finite to impossible. At p=.2, risk cap .1, coverage .5 and costs (1,2), overlaps 0, .04, .10, .20 give minimum expected fees 1.5, 1.70833, infeasible and infeasible. The worst endpoint remains sharp over an interval of overlaps under the stated assumptions. [Priority](../novelty/NOVELTY_AUDIT.md) · NOT_ESTABLISHED. The binomial screen, occupancy arguments and flow LP use existing tools. Hold the paper.

[Matched-cap study](CORE_PROTOCOL.md) · IMPLEMENTED and TESTED. The [table](../../frontend/lib/core.json) SHA-256 is eb1a29c573f1e46222c1fe34f43aae30c3a930e5fce5d080143c925a4a49c6fb. Four historical logistic and boosting outputs per row, converted to bits. The flow optimizer beats information gain in 12/36 cells, all at .1 risk, and ties in the other 24. At unit fees, actual spend 1.5 and .1 risk, the respective issue rates are 12.383% and 2.220%. Static order reaches 9.186% at the same spend. Immediate error reduction never issues there and spends zero. At looser risk caps a single model already suffices for full coverage at unit budget. A larger policy class must weakly dominate its restrictions in-table. These comparisons cannot establish predictive advantage on new firms or identify a causal source effect.

![All matched budget cells](core.svg)

The first column uses a narrower scale. Curves coincide in the last two columns. Lines connect computed caps. Fixed empirical law, no sampling intervals. No extrapolation to hidden cohorts.

## Runtime and data

The sidecar in backend/finrisk/assurance/shadow.py runs the actual pipeline and keeps diagnostic output separate. Registry replay binds one complete selector to a fixed design, costs, company IDs, labels, time and scope. HMAC tests use fixture keys. Missing credentials yield UNCALIBRATED. No score calibration or formal statistical authorization. Independent sampling, precommitment and reliable labels remain unverified. No automatic drift detector, online human referral or external calibration registry was deployed.

Of 90 cached filings, 87 support the ratio and 36 are below one. Stopping early on missing assets saves three of 180 logical reads. No inference about human savings or actual network charges. Apple 2021, Microsoft 2022 and Ford 2023 all abstain on partial and full inputs. Full [certificates](cases/) replay. The [stale reference diagnostic](../finriskbench/README.md) exposes the failure of accession-only checks on 770 planted stale values. The original 1,165 tasks are unchanged. No new adjudication. Nodavyr remains an offline public sample only. [E5](E5_DESIGN_NOTE.md) remains blocked. No external participants, independent study, new hidden labels or verified partnership.

## Reproduction and deployment

Use the locked research environment in [reproduction instructions](REPRODUCIBILITY_REPORT.md). Run from repository root.

```sh
python -m research.v050.core --check
python -m research.v050.plot_core
python -m research.finriskbench.challenge baseline
python -m research.v050.check
python -m scripts.verify_v042 --ci
pytest -q tests/test_frontier_shadow.py tests/test_attribution_challenge.py
(cd frontend && npm run typecheck && npm run lint && npm test && npm run build)
```

The core generator without --check also writes run-specific read times to .runtime/reads.json. No frozen artifacts are regenerated. The isolated paired, numerical, replay and challenge tests passed. The initial Python 3.12 PostgreSQL run passed 967 tests at 92.36% before adding the challenge test. Frontend passed 37 tests. [Container evidence and residual advisories](SECURITY_AUDIT.md) are commit-specific. Check [Actions](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/workflows/ci.yml?query=branch%3Apreview%2Fv0.5-statistical-assurance) for the exact checkout.

The [original production domain](https://financial-risk-agent.vercel.app/) served main 6a6f205 from frontend, deployment A18PFTLax7r8wvcxc6NVYA1zevn1. [Preview 0548f71](https://financial-risk-agent-bppxmr22j-siqiwang0712.vercel.app) served the new lab. Browser checks included changing source order, zero issued cases, Ford and the Assurance tab. At narrow widths the existing three-column decision summary overflowed. The follow-up CSS collapses it. A preview URL alone does not establish production promotion. Deployment and CI receipts created after this commit must be checked separately.

## Qualification receipt · f4bf320

[CI 47790822931](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/runs/47790822931) passed all four jobs on f4bf32003d510fbd2a6058f1cf735c2eee34b77b. Python 3.11 and 3.12 each passed 968 tests at 92.51% in CI and on local PostgreSQL. The frontend passed 37 tests, type checking, lint and production build. The isolated wheel imported the SDK and evaluated a paired cost, a binomial upper bound and a two-state LP. No package was published. Trivy artifact 16045654986 had zero fixable gate findings or secrets. The API retained 43 unpatched HIGH entries across 11 advisories. SHA-256 of the downloaded ZIP was 07a40ab364a28e46ac654b9071cfff90f5afdec4692794a9c38764f1620ee3cb.

[Preview f4bf320](https://financial-risk-agent-fbhaw09b6-siqiwang0712.vercel.app/) displayed the 12.38% result. Withdrawing the filing showed zero of four facts and withheld the proposal. At 390px viewport the document matched the client width of 375px. At 820px the last Telemetry tab still widened the document from 805 to 839px. The only subsequent application change confines scrolling to the tab strip. Its own CI and serving identity are separate.
