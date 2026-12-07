# Preview results · Level 1

![Exact source game, simulated acquisition and exposed risk curves](frontiers.svg)

[Grid](EXPERIMENT_PROTOCOL.md) · [Raw tables](results.json) · [Proofs](THEOREM_AND_PROOF_REGISTRY.md). This local development plan was written before the preview run. It is neither an independent preregistration nor a held-out study.

## E6 · constructed failure domains

Four raw IDs support a two-of-four gate. Removing any one preserves it. Three individual removals are necessary and sufficient, while one common filing outage destroys all support. Identifier deduplication leaves four distinct IDs. This example separates failure domains from counts without estimating outage probabilities.

For block sizes (8,1,1,1), three paid queries and three required valid sources at p=.8, hidden minimax coverage is .077576 versus .512 with visible membership. Both reach .8192 at eleven queries. The difference measures information access. Panel A is an exact calculation with no sampling interval.

## E7 · equal access, different rules

Each entry is mean coverage / mean cost. All policies have the same table, tests and hard caps. Means are over 20 seeded joint tables. Panel B shades ±1.96 standard errors across generated tables for DP only. No interval for the enumerated worlds within a table. Oracle markers overlap DP.

| Method | Cap 2 | Cap 3 | Cap 4 | Cap 5 |
|---|---:|---:|---:|---:|
| Seeded random | .078 / .443 | .206 / 1.609 | .265 / 2.326 | .437 / 3.794 |
| Static | .085 / .535 | .258 / 2.029 | .258 / 2.029 | .437 / 3.530 |
| Immediate greedy | 0 / 0 | .250 / 2.007 | .250 / 2.007 | .437 / 4.114 |
| Per fee | 0 / 0 | .250 / 2.007 | .250 / 2.007 | .437 / 4.114 |
| Conditional information | .203 / 1.119 | .284 / 1.789 | .359 / 2.558 | .437 / 3.004 |
| Dependency | .258 / 1.503 | .265 / 1.569 | .369 / 2.487 | .437 / 2.990 |
| DP and uncached oracle | .258 / 1.458 | .377 / 2.657 | .404 / 2.681 | .437 / 2.937 |

At cap 1 every method stops. At cap 2 the greedy tie selects index 0, whose required partner costs two more units, so its own continuation has zero value and it stops. At cap 3 information beats dependency on mean coverage, spending more. DP maximizes coverage at the same cap and often spends more in expectation. There is no matched-mean-fee dominance claim. At cap 5 every method attains the same coverage. Greedy tie order and the small path family limit generalization.

## Risk qualification · synthetic

With 20,000 replicates, any unsafe pass occurred 182 times with correction (.91%, exact 95% Monte Carlo interval .783–1.051%) versus 918 unadjusted (4.59%, 4.304–4.889%). Both rates happen to be below 5% in this design. This is an implementation check for A, not evidence of safety on firms. Independent binomial-CDF inversion tests check every nontrivial count through 44 admissions. The code also checks fresh-split and budget constraints with contract fixtures.

## E8 · exposed scores and reweighting

At margin .2 both historical boosting models issue 528/675. Value-only has 67 errors, value plus observability has 60. The latter conditional error moves from .11364 to .15007 when positive cases receive double weight, with coverage moving from .78222 to .76154. Logistic V and VO issue .57481 and .73185, with errors .26289 and .14372. See all thresholds, review and loss in results.json. Panel C shows fixed historical rows, with no independent sampling interval. Reweighting uses known labels for stress testing only. [Benchmark diagnostics](../finriskbench/README.md) cover other exposed strata. Provider and model shifts remain unevaluated on an independent panel.

## Filing cases and provider

The files under cases/ retain input locators, facts, calculations, reasons and complete verified certificates for AAPL 2021, MSFT 2022 and Ford 2023. All three use offline facts without verified passages. The scores are 19, 18 and 19. All abstain for insufficient verified evidence, unestimable fragility, unknown distribution and uncalibrated policy. No paper citation or successful automation was fabricated. Ford is an additional scope discrepancy.

The [public Nodavyr sample](https://github.com/siqiwang0712-commits/financial-risk-agent/issues/9#issuecomment-7385225862) matches both three-month columns of the [Apple 10-Q](https://www.sec.gov/Archives/edgar/data/320193/000032019326000020/aapl-20260627.htm) for six metrics after million-unit conversion, including 109,417 and 94,036 million net sales. [Check](provider_result.json) uses manually transcribed statement figures. A filing-level accession exists. The six financial records lack per-fact accession, concept, context ID and restatement fields. They cannot enter as verified facts. No public API call or partner endorsement.
