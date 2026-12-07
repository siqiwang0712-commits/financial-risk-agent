# FinRisk · Robust Statistical Assurance

**Level 1 research preview.** Baseline [0c50927](https://github.com/siqiwang0712-commits/financial-risk-agent/commit/0c5092799de403231acafa2cbd7bb73f9b529fb6). Stable runtime v0.4.2. [Acceptance matrix](ROBUST_ASSURANCE_CLOSURE_MATRIX.md) · [Proof](research/robust/THEORY.md) · [Prior work](research/novelty/NOVELTY_AUDIT.md) · [All cells](research/robust/results.json)

## A policy can fail even when every law is feasible

The old interval extension in step 5 designed for the largest overlap. That policy controls risk but can miss coverage at the smallest overlap. In the worked example the minimum expected fee rises from 41/24 to 41/22. A 70% target is feasible with knowledge of each law, yet impossible for a single policy. The finite price ratio is bounded sharply by 1/(1−2ε) in the tight-risk paired model. The proof gives an equality family. Even all proper marginals can miss a zero-error feasibility gap for odd numbers of observations. These results are model-specific. Publication priority remains open.

![Exact cost and all exposed development comparisons](research/robust/frontier.svg)

Panel A uses p=.2 and fees (1,2). Panel B shows expected issue mass on a fixed table, with hollow points for zero coverage or a breached constraint. Horizontal offsets separate methods. Neither panel estimates a population effect. There are no sampling error bars on deterministic optima.

## Checks and negative results

* **A.** Independent enumeration of 289 pure policies, including bit-dependent stops and both orders, followed by random mixing, agreed with rational elimination and sequence form on 192 inputs. All three found 57 infeasible. Maximum feasible cost discrepancy was 4.45×10⁻¹⁶ or less. Both numerical LPs use HiGHS. Their formulations are independent, their numerical kernels are shared.
* **B.** With three inputs, p=.2, unit fees, budget three and zero error, the parity and full-support laws give coverage 1 and 0. The test compares every labeled pair marginal. This is an obstruction to identification.
* **C.** The four existing OOF scores become paid bits at .5. SHA-256 of decimal padded CIK modulo three assigns remainder zero to the 228-row probe and the other 447 rows to fitting. Base learners and historical development already exposed these companies. RACE uses the empirical table and 12 bootstrap tables (seed 713), fees (1,2,1,2), depth three, and one randomized strategy across laws. The fixed order ranks training mutual information per fee. All methods optimize stopping. Hindsight alone sees probe labels in planning. Each cell requires positive issue mass, realized expected cost within budget and error mass within its limit (absolute tolerance 1e−8).

| Design | Passing cells / 9 | Mean coverage across all nine | Zero issue |
|---|---:|---:|---:|
| Static MI/fee | 4 | .556 | 3 |
| Nominal adaptive | 5 | .580 | 0 |
| Restricted robust | 6 | .465 | 3 |
| RACE | 5 | .483 | 0 |
| Hindsight upper reference | 9 | .620 | 0 |

At the 10% cap RACE incurs 20.2–20.6% conditional error on the probe despite low coverage. Bootstrap variation did not protect rare selected transcripts. At 20% and budget two the risk is .2006, still a failure. No superiority claim. Earlier 12 wins and 24 ties compare known-table optima in a different experiment.

* **D.** Sum the binomial mass of every common-error count at n=50,200,1000,5000 and t=.02,.04,.08. For known p=.2, q=.5, ε=.1 and 95% intervals, the maximum unsafe return probability across these cells was .04323 (rounded). At n=5000 and t=.08 every returned plan is unsafe, but a plan returns with probability only .000521. The guarantee is unconditional. This is a mathematical implementation diagnostic, with no financial calibration artifact.
* **E.** Inspect [Apple](https://www.sec.gov/Archives/edgar/data/320193/000032019321000105/aapl-20210925.htm), [Ford](https://www.sec.gov/Archives/edgar/data/37996/000003799624000009/f-20231231.htm) and [Microsoft](https://www.sec.gov/Archives/edgar/data/789019/000156459022026876/msft-10k_20220630.htm) consolidated balance sheets. All six USD totals match after multiplying millions by 10⁶. Apple reports September 25, 2021. The cached date September 30 is unsuitable as an exact statement date. Withhold exact-date support until reconciled. Microsoft's filing prefix belongs to a submitter, so the audit checks issuer CIK separately. These are exposed source cross-checks. No independent labels, exhaustive context or restatement review. [Original certificates](research/v050/cases) remain unchanged.
* **F.** No external pilot, human adjudication or third-party integration outcome. External utility remains unmeasured.

## Reproduce from the preview checkout

Use Python 3.12, the locked research extra and the commands below. Run generators in a disposable checkout. Floating optima can vary with solver versions. Verify residuals and feasibility before comparing bytes.

```sh
python -m pip install -c requirements.lock -e '.[dev,postgres,research]'
python -m research.v050.core --check
python -m research.robust.run
python -m research.robust.figure
python -m research.robust.qualification
python -m research.robust.filings
python -m research.finriskbench.interactive
python -m research.robust.site
pytest tests/test_robust.py tests/test_frontier_shadow.py
cd frontend && npm ci && npm run typecheck && npm run lint && npm test && npm run build
```

Results SHA-256 aacb92a14a4edb6c4523753d77750281d2d9080448fc1e79216aaaf787fe3376. The site snapshot includes the E4 input hash. [E4 P1](research/e4/public/readme_summary.json) uses 674 verified outcomes among 2,000, B6 minus B0 .030306, adjusted p .001499. The 675-row E4-S analysis is separate.

### SDK and boundaries

```python
from random import Random
from finrisk.assurance.sdk import execute, fit_laws, robust_pair, solve

print(robust_pair(.2, 0, .04, .1, .5))
laws = fit_laws([(0, (0, 0)), (1, (1, 1))], seed=713, replicates=2)
plan = solve(laws, (1, 2), .1, depth=2, budget=1)
if plan is not None:
    print(execute(plan, (1, 2), lambda index: (1, 1)[index], cap=3, rng=Random(7)))
```

A scenario contains a truth and paid observations, with −1 for failed reads. The optimizer accepts alternative finite laws or fitted samples. It still requires joint scenarios, even if no complete population table is supplied. Fixed order reduces query branching. Exponential growth remains in depth. No approximation ratio. Only use trusted plans and matched fees. Callback deadlines belong to the provider. Unseen transcripts reject. Imposing a tighter execution cap can invalidate the planned operating point. No output grants authority. Shadow replay now checks operator revocations by registry or selector digest. No live key, freeze or eligibility was created.

### FinRiskBench 2.0 development protocol

Pass a callable to `research.finriskbench.interactive.report`. It receives issuer, accession, cache period, challenge, prices, budget, remaining funds and prior purchases. Return `{"query":"assets"}` or `{"below_one":true,"cite":["assets","liabilities"]}`, using null and [] to abstain. The task is to compare the cached totals. A second representation of assets cannot establish liabilities. An injected EUR mismatch requires a backup read. Random caps restrict purchase and injected missingness tests abstention. Each variant reuses 87 public filings with two reconciled machine references. Baseline issues 87, 87, 43 and 50 answers respectively, with 174, 261, 86 and 174 reads. Zero observed mistakes reflect a deterministic consistency task. The protocol has no hidden independent test, agent sandbox or guarantee against memorization. Use separate processes and a private custodian for any blind comparison.

### Independent filing audit · unfrozen design

One issuer per independent unit. Sample original annual statements from a prespecified period and frame, excluding all development issuers and related groups before access. Lock source snapshots, context, scope, split and restatement cutoff. Separate custodians hold calibration and later evaluation keys. Freeze a complete selector including preprocessing, model, prompt, dependencies, fees, randomness, stopping, fallback, scope and code hashes. Two blinded readers independently record issuer, period, consolidated status, unit, concept and totals from original documents, with a third resolving disagreements. Keep all attempts in the denominator. Treat unresolved issued cases as errors, log abstentions and retain fees. Reject unadjudicable studies. Use one selected policy on fresh evaluation, without retuning.

For iid companies, risk cap .05 and δ=.05, zero errors need 59 issues for risk alone. Splitting δ across three constraints and K candidates gives 80 issues at K=1 or 107 at K=4. At 60% issue, 1% conditional error, two reads per case, hard cap three, mean cap 2.5 and minimum coverage .4, exact binomial summation gives individual-policy pass probability .98007 or .91746 at 500 companies, respectively. These are planning assumptions. At 250 companies the values fall to .65403 and .39507. A separate 500-company evaluation would require another 1,000 primary readings by two readers before adjudication. No eligible frame, authorized custodians, blinded labels or realized independent sample. No evidence for a future-event claim.

Deployment and CI are external, commit-specific records. Check the Actions run and Vercel deployment identity accompanying this report. The rollback baseline is dpl_5iSGGtMiMCcJekhuyX89AAqDFmAc. No E5 gate advanced.
