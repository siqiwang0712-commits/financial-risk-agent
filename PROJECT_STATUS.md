# FinRisk v0.5.1

**[v0.5.1 candidate](RELEASE_NOTES_v0.5.1.md) · previous release v0.5.0**

Use [Analyze](https://financial-risk-agent.vercel.app/analyze) for keyless SEC annual filings on this candidate or [Examples](https://financial-risk-agent.vercel.app/examples) to inspect saved reports without a key. Private files stay in the [workspace](docs/WORKSPACE.md).

The [product audit](V050_FINAL_PRODUCT_AUDIT.md) records tested providers and filings. The [research index](research/v050/README.md) covers Level 1 experiments. Risk scores remain uncalibrated. Only Assurance can authorize a decision. E5 remains pending.

See the [release notes](RELEASE_NOTES_v0.5.0.md) for packaging and deployment scope.

---

# Historical release records

## v0.4.2 — Security & Reliability Patch

Released: **2026-10-19**

Status: **RELEASED — SOURCE VERSION**. This records the source-version release, not
Git tag creation, GitHub Release creation or production container publication.

FinRisk is an evidence-grounded corporate-filing financial-risk analysis and
decision-assurance research system. Its authority path is:

```text
Analysis / Models / Rules / Agent → proposed_decision
→ AssuranceEngine → AssuranceResult → authorized final_decision → Decision Certificate
```

The [closeout audit](docs/RELEASE_AUDIT_v0.4.2.md) separates product validation from
[new retrospective development diagnostics](research/v042_experiments/EXPERIMENT_SUMMARY.md).
These experiments do not change production policy or execute E5.

Historical release: **0.4.2 · 2026-10-19**. This documentation update does not
create a GitHub Release or tag, publish images or execute E5. See the
[release notes](RELEASE_NOTES_v0.4.2.md) and
[security/validation report](docs/SECURITY_HARDENING_v0.4.2.md) for exact gate evidence
and residual base-image CVEs. Final remote CI and the non-publishing container
dry-run must be checked for the final source commit before promotion.

Provider redirects, LLM metadata roles, Assurance/certificate consistency, evidence
path binding, bounded body admission and worker reclamation are hardened. Verified
material paths require source evidence and source IDs (EV-01/EV-03); exact duplicate
paths cannot inflate coverage or dependency multiplicity (EV-02). Default
Assurance remains HEURISTIC_POLICY / UNCALIBRATED. Certificate hashes provide
content integrity, not issuer authentication; workers are not native-code sandboxes.
Prompt injection remains a residual boundary. E5 is BLOCKED / DRAFT_NOT_FROZEN.
Frozen E4, E4-S, E4-R and v0.4.1 historical evidence is unchanged.

The 2026-10-15 engineering record for `e41638d8` includes Python 3.11/3.12, frontend,
packaging, Docker, both Compose paths and PostgreSQL checks. Exact remote CI/dry-run
links are in the closeout audit. This documentation pass does not rerun those gates
or any research experiment. The dev-only `braces` advisory and eight unfixed API
base-image CVEs remain residuals; neither external validation nor a clean unfiltered
API image is established.

## Historical release record

### Historical v0.4.1 — Research Readiness & Strong Reference

Released: **2026-10-05**

Status: **RELEASED; PROSPECTIVE E5 AND EXTERNAL VALIDATION PENDING**

v0.4 separates prediction from authorization. Metrics, rules, models, fusion and Agent
reasoning emit `proposed_decision`; only `AssuranceEngine` can issue
`final_decision`. Both live assessment paths enforce a hash-verified
`AssuranceResult` publication boundary.

### Engineering maturity

Implemented:

- typed Assurance domain model, versioned policy and stable reason codes;
- verified evidence-path assurance with fail-closed semantics;
- deterministic leave-one-evidence-out fragility without LLM/provider calls;
- exact and clearly labelled greedy Decision-Sufficient Evidence search;
- `IN_REFERENCE` / `WARNING` / `OUTSIDE_REFERENCE` / `UNKNOWN` validity states;
- separate financial-value and reporting-observability vectors;
- DecisionBundle extended into a mutation-detecting Decision Certificate;
- proposal/assurance/final/certificate API semantics;
- Workbench hierarchy for proposed risk, Assurance status and final decision;
- E5 redesign as an unfrozen prospective Assurance study.

Maturity:

| Area | Status |
|---|---|
| Assurance Runtime | IMPLEMENTED |
| Internal development validation | COMPLETE |
| Synthetic development reference | IMPLEMENTED — `DEVELOPMENT_REFERENCE_ONLY` |
| Empirical development reference | IMPLEMENTED — `EMPIRICAL_DEVELOPMENT_REFERENCE_ONLY`; research only |
| External/production reference distribution | NOT ESTABLISHED |
| Calibrated admission policy | NOT ESTABLISHED |
| Prospective E5 validation | PENDING — NOT FROZEN |
| External/production/regulatory validation | NOT ESTABLISHED |

The default policy is `HEURISTIC_POLICY` and runtime calibration remains
`UNCALIBRATED`; no probability or finite-sample reliability guarantee is exposed.
Historical E1–E4-R artifacts remain unchanged.

Final normal CI and the digest-bound Container Release dry-run passed on runtime source
`00fc338f73be0529a4adc6a1705d518af7bf8030`. Both supported Python versions passed with
the unchanged 90% coverage gate; package installs, frontend, migrations, readiness,
Assurance/certificate replay and PostgreSQL restart persistence were verified. Exact
local/remote totals and retained scan evidence are in the
[final release audit](docs/RELEASE_AUDIT_v0.4.1.md). The closeout commit changes
documentation only; container publication and tag creation are maintainer actions.

### Research maturity

v0.4.1 adds a `DESIGN_EXPOSED_HISTORICAL_DEVELOPMENT` StrongTabularReference built from
675 E4-S verified companies/rows (235 events, 440 non-events), while conservatively registering all 2,000 E4-S
source companies for future E5 exclusion. Prespecified grouped nested CV selected `VO` +
Histogram Gradient Boosting (development OOF AUROC 0.881789; PR-AUC 0.828968). These are
retrospective development metrics, not validation. The score remains `UNCALIBRATED` and
production risk/Assurance behavior is unchanged.

The empirical reference profile is `EMPIRICAL_DEVELOPMENT_REFERENCE_ONLY`; S0/S1 are a
development dry run, while S2/S3/S4 are `NOT_ESTIMABLE_IN_V0.4.1`. E5 remains
`BLOCKED / DRAFT_NOT_FROZEN` and the unpublished 270-company exclusion remains a
cohort-freeze blocker.

Release hardening verifies Python 3.11 and 3.12, the 90% coverage gate, frontend tests /
types / production build, wheel and sdist installation outside the source tree, development
and release Compose paths, PostgreSQL migration and restart persistence, Assurance
certificate generation/replay, and frozen research integrity. See
[v0.4.1 release notes](RELEASE_NOTES_v0.4.1.md) and the
[development validation report](research/v040_development/VALIDATION_REPORT.md).

## Historical baseline: v0.3.4 — Hardened Boundaries & Verified Release Runtime

Status: release-candidate implementation. E1/E2/E3 and
`research/results/public_v1` are historical frozen artifacts and are not regenerated by
v0.3.4.

v0.3.4 is a hardening and architecture closeout release. The API, Agent and tool
registry reuse one configured `FinRiskPipeline`; runtime composition, transport schemas,
process isolation, frozen pilot projection and deployment-verification transport have
explicit owners. PDF inspection and analysis run behind killable process boundaries.
SEC and hosted-LLM endpoints, caches, document text and admitted evidence are validated
at their trust boundaries. The container release path builds once, verifies the candidate
digest through both the development overlay and operator-facing release Compose file,
then promotes that same digest.

The v0.3.3 foundation adds, on top of the v0.3.2 base: shared PostgreSQL rate limiting
with fail-closed behaviour, `DATABASE_URL_FILE` / `FINRISK_BOOTSTRAP_TOKEN_FILE`
mounted-secret support
(including in the migration job), bounded readiness probes that name a rejected
credential, a readiness probe that also verifies seven runtime schema sentinels
(`schema: "complete"`) rather than only that PostgreSQL accepts a connection, three
optional datastore timeouts (`FINRISK_DATABASE_OPERATION_TIMEOUT_SECONDS`,
`FINRISK_DB_RECONNECT_TIMEOUT_SECONDS`, `FINRISK_DB_CONNECT_TIMEOUT_SECONDS`) so an
outage answers in seconds instead of after the pool's 30-second default, and a Postgres
healthcheck that probes the container address instead of loopback.

Implemented prospectively: read-only frozen replay, dynamic Git-state provenance for new
experiments, label schema v2 compatibility, standalone-period FCF v2, PostgreSQL runtime
selection and CRUD, durable long-ID credentials, server-derived risk cases, authenticated
analysis endpoints, bounded PDF processing, complete fact-provenance gates, explicit
numeric abstention, versioned consistency policy, artifact-backed frontend pilot data,
semantic frontend tests and hardened container configuration.

The final v0.3.2 integrity pass uses the same strict aggregate/component debt semantics in
FSDS and CompanyFacts ingestion, groups standalone FCF by issuer fiscal year, and enforces
tenant plus entity scope from server-generated analysis snapshots through RiskCase
creation. Missing debt components remain unavailable rather than being coerced to zero.
Canonical Ohlson dummy coefficients and Beneish leverage inputs are regression-tested;
the available Piotroski implementation is explicitly a limited style proxy rather than a
claim of exact canonical fidelity. Evidence states are fail-closed: located or partial
material inputs cannot satisfy a verified proof gate.

## Three-layer Agent refactor

Fully implemented locally:

- Interface Layer: FastAPI transport and Next.js dashboard; no financial formulas in the frontend.
- Agent Reasoning Layer: typed `AgentState`, explicit planner, orchestrator, registry calls, conclusion verification, reflection, synthesis and terminal abstention/review states.
- Tool / Code Layer: PDF/XBRL ingestion, normalization, metrics, traditional models, configured rules, evidence retrieval/verification, contradiction detection, period comparison, missing-data detection and risk-signal calculation.
- Public workflow trace shows plan/tool/status/result summaries and evidence references, never hidden chain-of-thought.
- Material conclusions use `Claim → Evidence → Tool/Rule/Model → Rationale → Confidence`.
- Risk score, confidence and evidence coverage are separate output fields.

v0.3.1 is the immutable historical empirical baseline. The current release gate covers
Python 3.11 and 3.12 with a 90% minimum coverage threshold. PostgreSQL 17
migration/restart persistence passed in both direct runtime validation and the
production-overlay Docker smoke, and remains mandatory in CI.
E1/E2/E3 exact-byte hashes and the v0.3.0 `public_v1`
snapshot are immutable historical evidence, not current-code regeneration targets.

Status date: 2026-09-23. This remains a research prototype. Predictive superiority, population probability calibration, external validation, production SLA and regulatory compliance are not established.

## Fully Implemented

- v0.3.1 decision invariants: non-compensatory severe-dimension floor, missing-dimension exclusion, adverse-evidence monotonicity and verified-evidence de-duplication scoped per risk dimension. The de-duplication helper is a library capability; the Agent decision path consumes per-dimension maxima directly and does not call it.
- Claim-conditioned evidence checks with target, direction, horizon, basis, qualifiers, required constructs and explicit `CLAIM_CONTEXT_INCOMPLETE` outcomes.
- Explicit `UNCALIBRATED / CALIBRATED_INTERNAL / VALIDATED_EXTERNAL` maturity semantics; uncalibrated evidence quality is never emitted as reliability or probability.
- Replayable component delta telemetry for XBRL, rules, traditional models, narrative, Critic, Verifier and fusion. This is observational telemetry, not Value of Information.
- Stable decision reason codes included in fusion, trace and DecisionBundle outputs.

- Temporal entity risk snapshots, deterministic risk/evidence deltas and evidence-linked change attribution.
- Seven-relation temporal evidence graph, tenant-scoped timeline API and PostgreSQL migration.
- Model Applicability Router, calibration utilities, risk–coverage curves and selective automation policy.
- Structured Analyst–Critic–Verifier challenge record and content-addressed DecisionBundle.
- Risk Case action ownership, deadline, resolution-evidence gate, monitoring state and reason-required reopen.
- SEC ticker-to-CIK/latest 10-K/10-Q metadata path, Failure Lab and synthetic-only Human–AI analysis pipeline.

- Decision-grade provenance projection: reason code, source evidence, rule/model and fusion versions, coverage/confidence/disagreement, fusion role and verified-path status.
- Canonical immutable analysis snapshots with input/output/document/component hashes and non-destructive replay diff.
- API authentication now resolves tenant/user/role from hashed server-side credentials; caller-supplied role impersonation was removed. Rotation revokes the previous key.
- Final-state proof gate: a case cannot be accepted or resolved without a verified decision trace.
- Benchmark protocol utilities for company-disjoint/leakage validation, dual review/adjudication, deterministic logistic/stump baselines, selective coverage, false-negative cost, ranking and calibration curves.
- Model lifecycle validation gates, champion/challenger recommendation without automatic promotion, score/coverage drift checks, correlation IDs and redacted structured stage logs.

- Enterprise domain core: organizations/entities, tenant enforcement, Admin/Risk Manager/Analyst/Reviewer/Viewer RBAC, versioned KRI policies, risk cases, lifecycle transitions, mandatory-reason overrides and append-only audit events.
- Failure-aware fusion interface with weighted average, max severity, hierarchical escalation and interpretable interactions; separate severity, trajectory, coverage, confidence, disagreement and decision fields.
- Deterministic scenario shocks, temporal trajectory classification, six-state disclosure-tension taxonomy, idempotent job queue semantics, hashed API-key abstraction, shared PostgreSQL rate limiting (with an in-process fallback for local runs) and tenant-safe document-storage protocol.
- Enterprise REST endpoints for the wired runtime: organizations, entities, risk cases and their lifecycle, portfolio overview, policies, analysis snapshots, temporal risk snapshots/timeline, applicability, selective decision, fusion, scenarios and audit events. The PostgreSQL migration additionally provisions documents, jobs, model registry, alerts and validation-record tables, plus the temporal evidence graph and shared rate-limit store; the reserved tables are schema-only and are not exposed as runtime endpoints.

- Existing deterministic metrics, four traditional models, 68-rule engine, eight dimensions, evidence graph, confidence decomposition, FastAPI, Next.js and PDF/text reporting remain intact.
- SEC Company Facts XBRL normalization with US GAAP as the primary mapped taxonomy and limited mapped IFRS concepts; fiscal year, unit, taxonomy, concept, accession, filed date, period, restatement and source URL provenance are retained.
- Cross-source reconciliation with tolerance, explicit match/conflict/single-source states and XBRL authority—never silent averaging.
- Real OpenAI-compatible narrative provider with strict JSON Schema plus Pydantic validation, bounded retry, prompt version, injectable offline transport, token/cost/latency/status JSONL logging and environment selection. The LLM cannot compute financial outputs or scores.
- Multi-dimensional narrative–numeric consistency checks for liquidity, solvency, profitability, cash flow, earnings quality and going concern, with traceable metric/value conflicts.
- Frozen three-company public pilot, company-disjoint splits, five baselines, five ablations, deterministic CSV/JSON/SVG output and 2,000-sample seeded company bootstrap intervals.
- Real local dashboard screenshot and Intel 2024 sample text/PDF assessment.

## Partially Implemented

- Temporal intelligence is implemented, fixture-tested, and executed as numeric B6 across 30 E3 company trajectories. The held-out test is underpowered, and document/evidence attribution usefulness is not validated.
- Calibration calculations and policy gates are implemented; reliability is not calibrated on a sufficient held-out dataset.
- Analyst–Critic–Verifier uses structured deterministic verification around existing semantic extraction; paid-LLM role comparison is NOT RUN.

- SEC ingestion: normalization/reconciliation and rebuild client exist, but the live Company Facts endpoint returned HTTP 403 in this environment. Inline filing HTML and annual-report PDF remain separate inputs rather than a fully automated filing bundle downloader.
- Public benchmark: actually executed, but only three technology companies and one single-reviewer label. It is useful for pipeline/error discovery, not inference.
- Empirical numeric benchmark E3: EMPIRICALLY RUN. Sixteen official SEC 2021Q1–2024Q4 statement archives produced 90/90 filing-level feature observations plus a separate label-only outcome pool. PIT integrity: PASS; company overlap 0; future leakage 0; dataset hash `d3f48b35bdd5af556628b5ee43bc60392fc8c8aa8f5773fddeac37bb2ce08254`. The frozen endpoint yielded 42 verified labels (34 negative, 8 positive), 6 review-required cases, 17 true no-eligible-outcome records and 25 right-censored records. The six-observation held-out set has one positive; B0/B1/B2/B6 all missed it. Bootstrap: 691 valid, 309 single-class invalid, `CI_NOT_ESTIMABLE`. E3 experiment hash: `522aada4f12f1656e308f8907c87075402c25d20e7d752bde47b81f0fd1e98c4`; deterministic replay PASS. E1/E2 remain immutable.
- Extraction validation: MACHINE RECONCILIATION RUN, HUMAN GOLD NOT ADJUDICATED. SEC presentation-to-number reconciliation produced 1,165 comparable fields, with 1,164 agreements (99.914%). The Ford 2023 net-income construct mismatch remains `MANUAL_REVIEW_REQUIRED` rather than being tuned away.
- Reviewer independence: neutral machine Reviewers A and B completed 90/90 paired reviews with 90/90 normalized-state agreement. Status is `COMPLETE_MACHINE_ONLY`; human gold remains `NOT_ADJUDICATED`.
- LLM integration: production adapter is implemented and mock-tested; v0.3.3 was smoke-tested against a real OpenAI-compatible endpoint (ChatAnywhere-hosted `gpt-5`, validated provider identity and schema-valid output, 17/17 provider + 11/11 PDF + 30/30 frozen-round assertions; mock fallback was not triggered). The validation credential is a temporary runtime key only and must be revoked/rotated before production use.
- The backward-compatible `confidence` field remains in legacy assessment objects, but v0.3.1 labels it as an uncalibrated evidence-quality index and exposes separate coverage, disagreement, reliability and calibration status.

## Not Implemented

- Real participant Human Only versus FinRisk Assisted study; only protocol, validation and analysis code exist.
- Production chaos tests for PostgreSQL, object storage and workers.

- Independently double-annotated, adjudicated, sector-diverse benchmark large enough for a confirmatory hypothesis test.
- Human-adjudicated XBRL extraction accuracy on a frozen independently labelled gold set; only machine reconciliation has run.
- Production OCR, filing bundle orchestration, distributed worker deployment, external object storage, SSO, malware scanning and deployment hardening.
- External or managed PostgreSQL deployment validation. Local and CI PostgreSQL 17 validation exists; no production database was provisioned.
- Calibrated probability of default. The heuristic score is explicitly not a bankruptcy probability.

## Current Engineering Verification

Current commands, test totals, coverage, warning classification, packaging and exact
remote verification links are centralized in the [v0.4.1 release audit](docs/RELEASE_AUDIT_v0.4.1.md).
Both supported Python interpreters pass the full local suite with the unchanged 90%
coverage gate; frontend and clean installed-wheel checks also pass. Local tests without
a running PostgreSQL/HTTP stack retain explicitly environment-gated skips, not blanket
exceptions. The current local gate stops at Docker because this host's Desktop engine
does not start. Docker/PostgreSQL checks passed remotely in normal CI run
[37302574534](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/runs/37302574534)
and Container Release dry-run
[37302629899](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/runs/37302629899)
on the tested runtime SHA above. This does not retroactively make the local Docker gate pass.

Engineering verification is not external production operation, prospective predictive
validation, probability calibration or regulatory validity. E5 remains unfrozen.

## Experiments Completed

- E4 out-of-time evaluation on locked v0.3.4: 2,000 company-disjoint FY2024 filers selected
  before outcomes were visible, 674 deterministically verified outcomes and 235 events. B6
  over B0 is `ESTABLISHED_E4` (+0.030 paired AUROC, 95% CI +0.014 to +0.048, Holm-adjusted
  p=0.0015); the Local Agent and Hybrid comparisons stayed `EXPLORATORY_E4` because only five
  paired events were available. Canonical detail: `research/e4/public`.
- E4-S statistical audit: E4's P1 p-value targets `H0_independence` rather than the
  `H0_equality` claim attached to it and sits at the attainable floor `1/2001`; at E4's
  design point the procedure is nonetheless close to nominal, so E4's numbers stand and only
  its justification changes. E4's exact per-observation rows remain
  `NOT_INDEPENDENTLY_REPRODUCIBLE`. Canonical detail:
  `research/e4_statistical_audit`.
- E4-R automated robustness study: on E4-S's replication cohort, B6 − B0 reproduces
  (+0.0264, Holm p=0.0014) and the gain is entirely mechanical through the temporal block,
  but strong tabular baselines beat B6 decisively (+0.180 AUROC for the prespecified boosting
  challenger) and a material share of that advantage is reporting/missingness structure
  rather than financial-value signal. Remains `POST_HOC_AUTOMATED_ROBUSTNESS`. Canonical
  detail: `research/e4r_automated_robustness`.
- `finrisk-sec-mini-v1`: Apple/Microsoft/Intel FY2024, company-disjoint train/validation/test.
- Five baselines and five ablations run on frozen observations.
- Full Hybrid: risk F1 0.000, contradiction F1 0.667, decision coverage 2/3, covered accuracy 0.500 [0,1], ECE 0.407.
- Ratios Only: risk F1 1.000 on n=3. This is not evidence of superiority; the sample is too small.
- Detailed results: `research/results/public_v1`; failures: `research/error_analysis.md`.
- v0.3.1 diagnostic output: `research/results/v0.3.1`. Integrity-fusion deltas versus legacy fusion on the same v0.3.1 evidence were 0, +4 and 0; the pilot contradiction F1 was 1.000 while risk-classification F1 remained 0.000. These n=3 observations do not establish predictive superiority.
- The pre-registered 30-company cross-sector registry has now been materialized as the E3 numeric corpus: 30 companies x 3 fiscal years, or 90/90 filing-level feature observations. These observations are included in the numeric E3 results. Narrative-document validation, human adjudication and 25 outcome records beyond the available 2024Q4 data horizon remain incomplete and are not represented as validated results.

## Experiments Pending

- E5, the future confirmatory study, now has one authoritative but deliberately unfrozen
  S0-S4 contract and a fitted historical-development S0 reference. It still needs the
  S0 artifact bound into the E5 freeze, a genuinely new untouched time window, a prospective
  cohort freeze, and a published 270-CIK exclusion
  set so company-disjointness can be proven. B0/B6 remain historical anchors rather than
  the competitive reference. See `research/e5/README.md`.
- Acquire the required official 2025 SEC outcome archives from a permitted network to resolve the 25 right-censored records, and complete human-adjudicated extraction validation; current extraction figures measure machine reconciliation agreement only.
- Run the real LLM baseline with a frozen model/prompt/pricing configuration.
- Double annotation, adjudication, more companies/sectors and a locked confirmatory test.

## How to Run

```powershell
python -m pip install -e ".[dev]"
$env:PYTHONPATH="backend"
python scripts/run_public_benchmark.py
python scripts/generate_public_sample.py
pytest --cov=finrisk --cov-fail-under=90
```

Set `FINRISK_LLM_PROVIDER=openai` and `OPENAI_API_KEY` only when intentionally running a paid provider. Set explicit per-million-token costs because price defaults are zero.

## Best Demo Workflow

Start with the synthetic offline assessment and show the risk severity, proposed decision,
Assurance status, authorized final decision and Decision Certificate as separate objects.
Then inspect the evidence path, fragility and distribution diagnostics before opening the
historical Intel failure case and E4/E4-S/E4-R results. Keep synthetic development behavior
separate from historical empirical evidence.

## Main Technical Contribution

A provenance-preserving authority boundary between risk prediction and decision
authorization. Deterministic computation and constrained semantic reasoning may propose a
decision; only policy-bound, verifiable Assurance may authorize it, with evidence,
fragility, validity and replay state retained in a Decision Certificate.

## Main Research Insight

E4 found a limited B6-over-B0 ranking improvement on its verified subset, while E4-S
corrected the inferential justification and E4-R showed that strong learned tabular models
substantially outperform B6, with reporting availability carrying material signal.
Agent/Hybrid incremental value remains unestablished. v0.4 therefore strengthens issuance
controls without claiming a stronger predictor.
