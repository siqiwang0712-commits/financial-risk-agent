# Annual analysis architecture

[Product checks](ANNUAL_CHECKS.md) · [Validation and data](../research/annual_panel/README.md) · [Online deployment](ONLINE.md) · [Assurance internals](assurance_architecture.md)

The application has one normalized filing and three independent questions. What do the annual rules establish? How does the company compare with peers? How high does it rank on the historical deterioration model? Only the rules and the applicability of their reference can affect a decision.

```mermaid
flowchart TD
  A["SEC 10-K and Inline XBRL"] --> F["Verified filing and comparative columns"]
  F --> S["Corporate or bank checks"]
  F --> P["SIC applicability"]
  F --> T["Nonfinancial ranking"]
  F --> B["Parent capital match"]
  H["FFIEC year-end data"] --> B
  S --> D["Evidence paths and assurance"]
  P --> D
  D --> R["Assessment and certificate"]
  T --> R
  B --> R
  R --> V["Web and downloads"]
```

| Responsibility | Owner | Invariant |
| --- | --- | --- |
| Acquisition and reconciliation | [acquire](../backend/finrisk/acquire.py), [inline](../backend/finrisk/inline.py) | Bind issuer, accession, period, units and source text. Retain conflicts. |
| Rules and bounds | [screening](../backend/finrisk/screening.py), [banking](../backend/finrisk/banking.py) | Exact values or provable bounds. Count alerts among answered questions. |
| Decision eligibility | [annual_decision](../backend/finrisk/annual_decision.py), [industry](../backend/finrisk/industry.py) | Leave the issuer out. Test minimum support and range. Preserve escalations and missing evidence. |
| Decision authority | [agent](../backend/finrisk/agent/orchestrator.py), [assurance](../backend/finrisk/assurance) | Evaluate coverage, contradictions and evidence removal. The annual route has no automated credit authority. |
| Read-only context | [outlook](../backend/finrisk/outlook.py), [regulatory](../backend/finrisk/regulatory.py) | Use archived model or matched consolidated capital returns. No change to alerts, dimension scores or approval. |
| Rendering and verification | [annual brief](../backend/finrisk/annual_brief.py), [annual report](../frontend/components/AnnualReport.tsx), [downloads](../backend/finrisk/exports.py), [verifier](../scripts/verify_online.py) | Recompute from the same frozen inputs. Browser scenarios stay local. A digest checks integrity without authenticating the filing. |

## Data lifecycle

The [offline pipeline](../research/annual_panel) downloads and checks archives, extracts rows, fits a model, writes predictions, evaluates outcomes and generates reference tables. The live package reads three compact hash-pinned artifacts. It never needs to fetch a bulk archive or fit a model during a user request. Keep previous reference bytes for legacy download verification. A revised peer period or a new regulatory release requires a versioned rebuild, test rerun and snapshot refresh.

The API returns `assessment.annual_screen` with `checks`, `admitted`, `peers`, `outlook` and `regulatory`. Missing context stays null. An applicable nonfinancial filing may publish a historical percentile. Banks may publish a consolidated year-end FR Y-9C match. The six bank checks use a different set of inputs, so capital percentiles alone cannot validate their decision range. The same-period regulatory snapshot may contain subsequent revisions and is never a point-in-time predictor.

## Release checks

1. Reproduce the [public panel](../research/annual_panel/README.md#reproduce). Compare committed predictions before evaluation. The offline CI test recomputes discrimination from the paired files, verifies issuer separation and reconstructs outcomes.
2. Check every archived JSON and certificate with `python -m scripts.verify_online`. Compare report decisions, alerts, unmatched cases and percentage units. For legacy downloads the verifier selects the archived reference identity.
3. Regenerate the preview identity with `python -m scripts.preview_identity`. Pin the web dependency to a reachable commit containing the runtime. Run Python CI, frontend checks, production build and image checks before promoting any candidate.
4. Keep [independent calibration](../scripts/annual_calibration.py) blocked until the E5 protocol, identities and isolation evidence exist. A successful retrospective build confers no additional decision authority.

## Verification loss and offline replay

The annual route records two different questions.

- In new assurance records, `evidence_fragility.ablations` has scope `PROPOSAL_ONLY`. Removing existing paths recomputes fusion, so `final_decision_impact` is null. The legacy boolean in older certificates measured only proposal changes. The validator accepts consistent historical records and rejects mixed schemas.
- [Final sensitivity](../backend/finrisk/annual_sensitivity.py) runs **after** authorization. For each verified SEC numeric source used by a verified material path, downgrade every alias of that source to located Company Facts. Amounts stay fixed. Repeat screening, reference applicability, review and authorization, stopping before any more trials or report generation. The new assessment field `final_sensitivity` contains both outcomes, blockers, periods, affected inputs and admission status. These trials measure dependence on verification. They cannot estimate error rates, detect shared source errors or test the removal of narrative evidence.

The request evaluates at most 24 eligible IDs in sorted order. This bounds added work. Capped and failed trials appear in `not_evaluated`. The denominator includes completed trials only. No completed trials gives a null change count. The original decision remains the only published decision. The report and CSV give counts. The technical JSON binds the detailed results to the certificate's output digest.

A new text snapshot stores a [versioned disclosure record](../backend/finrisk/agent/frozen.py) with accepted claims, rejected count, failure status and historical estimated cost. The evidence verifier checks accepted quotes against frozen pages again. Unverified claim text, credentials and provider exception messages are unnecessary. Protect private snapshots like the original filing. Replays do not run a provider or retrieve SEC content. Version mismatches, missing disclosure material and integrity failures stop replay. A new model interpretation requires an explicit new analysis. The persistence adapter rebuilds the agent summary and lists any integrity-checked filing metadata carried forward without reacquisition.

The annual policy identity now depends on the peer reference. Model and regulatory artifacts have separate component identities. Both readers run **after** authorization. On failure the affected output is null with status `UNAVAILABLE`, a safe log entry and a report notice. The unavailable component is recorded for deterministic replay even after recovery. `NO_MATCH` covers ordinary missing inputs or unmatched records and `NOT_APPLICABLE` identifies an unused route. The verifier still requires the correct historical artifact for an originally present value. Invalid core peer artifacts remain blocking.

See the [full holdout analysis](../research/annual_panel/SELECTION.md) for the separate question of outcome coverage under review budgets.

## Joint evidence loss and follow-up

[Joint trials](../backend/finrisk/annual_sensitivity.py) consider pairs of distinct verified SEC evidence IDs. Source aliases travel together. Each trial follows normal screening and authorization with both verifications downgraded. A joint-only change requires two unchanged completed single trials and a changed paired decision. No probability or causal inference is implied. We cap single trials at 24 and pairs at 78. Candidates are ordered by the number of single changes, then by decreasing breadth of affected inputs, then by IDs. Counts of unevaluated pairs include capped and failed work. This is a deterministic search, not a random sample. Old downloads lacking the new component keys replay their original single-source algorithm.

[Acquisition](../backend/finrisk/acquire.py) can request up to two US GAAP Company Concept lookups per annual analysis using the existing SEC client, pacing and retry policy. It searches only missing current-period inputs with an inline candidate, recomputing priorities after each lookup. No arbitrary URLs or new model calls are accepted. Reconciliation checks identity, concept, units, accession, period, form, filing date and exact amount against Inline XBRL. An unavailable response cannot supply a value. A mismatch blocks clearance. These are different views of the same issuer disclosure. A verified match is not independent confirmation of the issuer's accuracy. The attempt trail is part of the frozen annual input. Replays never repeat the lookup.

[Scheduling](../backend/finrisk/review_plan.py) enumerates field sets of size at most three, maximizing the number of open checks whose listed gaps are covered, then the number of covered dependencies. Covering gaps does not promise a pass. The queue gives conflicting sources and elevated alerts precedence over routine requests. It ranks cases within a route by elevated alerts, then by observed joint-only changes. The pair count is a diagnostic tie-breaker and can depend on how many inputs were eligible. The queue never changes decisions. Distinct snapshots are kept and repeated exports are deduplicated by input and output digests.

Run a local queue using downloaded report and certificate pairs. The CLI verifies each pair, separates assigned and waiting cases, and reports the number of completed screens. It sends nothing to reviewers.

```sh
python -m scripts.review_queue --budget 1 \
  --pair frontend/public/examples/home-depot.json frontend/public/examples/home-depot.certificate.json \
  --pair frontend/public/examples/jpmorgan.json frontend/public/examples/jpmorgan.certificate.json
```

## Dependency boundary

Text and annual reports now use the existing PyMuPDF engine with built-in fonts. The runtime, test, PostgreSQL and numerical research environments no longer depend on ReportLab, Matplotlib or Pillow. Strict lock auditing remains enabled. Historical chart rendering has a separate `plots` extra that excludes Pillow through 13.0.0 due to [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). At the time of the change no newer Pillow was published. Chart regeneration therefore remains unavailable in a clean install until a compatible audited version is released. Existing figures and numerical verification remain available.

## Controlled missing-input exercise

With the development dependencies installed, run `python tests/test_joint_review.py` from the repository root to reproduce [the masked-field results](../research/annual_panel/masked.csv). For three reconstructed filings, remove each available input in a fixed nine-field list from Company Facts, keep the inline observation, and compare an unavailable Company Concept response with an exact match. The 26 paired trials comprise 15 REVIEW to PASS, 3 ABSTAIN to PASS, and 8 REVIEW to REVIEW. All eight Home Depot cases retain review. The synthetic supplement is deliberately available and consistent in the second arm. No live recovery rate or accuracy estimate follows from these counts.

## Learning from verified recovery

The [online scheduler](../backend/finrisk/recovery_policy.py) keeps the two-request ceiling. Its order first maximizes complete checks and then covered dependencies. Historical utility breaks ties, with stable field order for equal estimates. An unobserved or lightly sampled field uses the prior until four observations. A bank and a corporate filing have separate histories. The [historical filing experiment](../research/annual_panel/FOLLOWUP.md) uses the same scoring formula in a separate task. Its rates never become Company Concept priors.

Basic SEC analyses record an attempt after the certificate verifies. Success requires a corroborated Company Concept value. Gain requires a final PASS or FLAG, a clean filing, and a completed same-period sensitivity trial where withdrawing verification of that field alone brings back REVIEW or ABSTAIN. Both directions of conclusive decision earn the same credit. Elapsed request time includes reconciliation and upstream waiting. The 5-second cap limits the effect of slow outliers on the score. The history excludes the current filing, retains the first attempt for each scope, filing digest and field, and bounds storage to 4,096 records. Replays and disclosure-provider runs never add observations. A failed or busy store falls back to the deterministic default. Priorities and aggregate counts used in the report are frozen with acquisition evidence. Replays do not read the store.

Without dedicated storage, a standalone worker keeps its history in the process. For a persistent local service, create a private directory and configure a service-owned SQLite file before launching the gateway.

```sh
mkdir -p .runtime
export FINRISK_RECOVERY_DB="$PWD/.runtime/annual-recovery.sqlite"
python -m scripts.annual
```

Keep the file out of source control and use separate files across trust boundaries. Storage includes hashed accession identifiers, screen family, field names, success and gain bits, and request latency. It contains no user queries, report text, credentials or contact details. Ephemeral deployments lose process-local observations on restart. This observational policy does not estimate counterfactual results of unrequested fields. It cannot change the thresholds or skip evidence checks.

## Prospective recovery operations

The annual launcher now defaults to a local SQLite journal in `.runtime/annual-recovery.sqlite`. For a long-lived shared or serverless service configure **one** of `FINRISK_RECOVERY_DB` (a private persistent SQLite file) or `FINRISK_RECOVERY_DSN` (a dedicated PostgreSQL database with the postgres extra). The PostgreSQL role needs initial table and index creation rights. Use a different store for each deployment, pilot and trust boundary. The public gateway never borrows the enterprise DATABASE_URL. Unconfigured standalone workers retain process-local learning. An unavailable configured journal suspends adaptive scheduling and the additional cash statement path. Standard evidence collection and authorization still run.

The [prospective journal](../backend/finrisk/recovery_validation.py) supersedes the bounded cache for configured online SEC requests. Its dedicated tables preserve enrollment, outcomes and independent reviews across restarts. The old cache lacks split and outcome information and is excluded. The most recent 4,096 completed training filings in the same family supply estimates. The full journal remains available for validation. Protect it with service-only access, encrypted storage and the operator's retention controls. Issuer and accession digests are pseudonyms for public identifiers. The journal contains candidate names, order, timestamps, costs, decision and certificate digests, with no contact address, client IP, API key, company query or statement text.

The first eligible request reserves its filing before supplemental network I/O. Retries cannot overwrite the first enrollment or outcome. An interrupted reservation remains visible as unfinished. All years of a given issuer stay in a stable split, 60% learning, 20% fixed order and 20% adaptive validation in expectation. Only learning observations affect ranking. The evaluation arms cannot train on themselves or each other. The current issuer is excluded from its own estimate. The ranking distinguishes concept lookups from cash statements and tracks PASS and FLAG impacts symmetrically when withdrawal returns REVIEW or ABSTAIN. An acquisition failure still costs time. A two-fetch statement competes only with a single alternative covering one check and with at least four observations on each method. No more than two supplemental fetches are scheduled. Policy estimates travel with the frozen report. Disclosure reruns and offline replays never train the journal.

For a local installation the operator can inspect a cohort and retrieve the certificate hashes awaiting review. Use the same storage configuration as the service.

```sh
export FINRISK_RECOVERY_DB="$PWD/.runtime/annual-recovery.sqlite"
python -m finrisk.recovery_validation
python -m finrisk.recovery_validation --pending
```

Match the hash against a saved certificate and independently check the filing, its evidence and the decision. Enter only a definitive verdict, using a distinct review record reference. Leave inconclusive cases pending. The reference is hashed. The CLI does not authenticate the reviewer or determine whether a judgment was truly independent. Restrict write access accordingly.

```sh
python -m finrisk.recovery_validation --adjudicate "$CERTIFICATE_HASH" "$VERDICT" "$REVIEW_REFERENCE"
```

Supported verdicts are `SUPPORTED` and `UNSAFE`. The first judgment is immutable through the CLI. An unsafe verdict suspends learned ordering and the supplemental statement route for subsequent sessions. The operator report counts the first eligible filing per issuer for comparison, exposes unfinished reservations and keeps both withholding decisions separate. The first 300 distinct issuer clearances in each evaluation arm require independent adjudication. Under independent Bernoulli sampling and zero errors, the one-sided 95% upper bound per arm is approximately 0.994%. No bound is reported early. `WINDOW_MET` is a diagnostic milestone. It cannot change authorization rules, certify superiority or establish E5 readiness. Check changed orders and selection bias before making any comparison.

See the [pilot, validation limits and unresolved issuers](../research/annual_panel/PROSPECTIVE.md).

### Hosted validation

Vercel requires a dedicated sensitive `FINRISK_RECOVERY_DSN`. The production and protected v0.5.1 preview targets use different Neon branches created before enrollment. Use a clean branch for any new experiment. Never fork a live evaluation ledger into a test environment. Each connection checks the database environment, protocol and grants before touching observations, with TLS hostname verification and bundled trust roots. Missing or incorrect credentials suspend the adaptive routes. The primary annual report still runs. Hosted workers never use the enterprise database or a temporary SQLite file.

To reproduce provisioning, create a dedicated PostgreSQL database per environment. Have its owner execute the statements from `finrisk.recovery_store.bootstrap("preview")` or `bootstrap("production")` in order. Create two read-only login roles with SELECT on the public tables and no schema creation rights. Apply `finrisk.recovery_store.grants()` to allow only the required inserts. Deploy only the `recovery_ingest` connection to the web service. The `recovery_reviewer` credential belongs in a separate operator environment. Do not give its connection string to the runtime or client.

A GET to `/api/online?recovery=1` returns READY only after an idempotent revision receipt is committed and read back on a fresh connection. The result is cached for up to five minutes per process. It does not count as a trial. A 503 indicates that readiness has not been established. Check the pinned runtime, role, branch and TLS configuration before routing traffic.

Set `FINRISK_RECOVERY_REVIEW_DSN` in the operator's secret manager. The commands below require the matching branch and role. Review the first eligible filing per issuer, both groups independently, without replacing a pending case. One unsafe result anywhere suspends the adaptive routes. Verify the filing and its evidence independently before entering a verdict. Review references must be unique. Do not use the system's own output as an external verdict.

```sh
python -m finrisk.recovery_validation --environment production
python -m finrisk.recovery_validation --environment production --queue
python -m finrisk.recovery_validation --environment production --pending
python -m finrisk.recovery_validation --environment production --adjudicate "$CERTIFICATE_HASH" "$VERDICT" "$REVIEW_REFERENCE"
```

The queue gives the next pending cases within the two fixed windows. The report shows remaining clearances and outstanding reviews separately. Each hosted PASS stores a limited evidence packet with public filing identifiers and URLs, checksums and acquisition fields in the same transaction as the result. Preserve the separate downloaded certificate for matching by hash. Full reports, client search terms, account identity, IP addresses, contact details and model keys are excluded from the journal.

See the [isolated live exercise and follow-ups](../research/annual_panel/EXTENSION.md) for scope and limitations.

### Autonomous SEC collection

The production scheduler calls `GET /api/prospect` once a day in the 09 UTC hour. Set a sensitive, random production-only `CRON_SECRET` of at least 32 characters. Vercel sends it as a bearer credential. No query can select an issuer, an upstream URL, a budget or an environment. Apply the additive statements in `recovery_validation.PROSPECT_SCHEMA` as owner followed by `recovery_store.grants()` on **each** existing branch before deployment. Check that the two service roles have SELECT on all 11 tables, INSERT on nine and one respectively and no destructive permissions. The earlier runtime ignores these five new tables, so binary rollback does not require a database rollback.

The scheduler takes an atomic UTC-day claim, even on a manual start. One invocation can select up to 18 new issuers and issue at most 120 sequential SEC requests. A 142-second soft deadline leaves time for shutdown. A 403, 429 or Retry-After stops further calls. The daily claim survives an interrupted process. Compare prospect_pick_v1 against prospect_fetch_v1 to identify interrupted fetches. Compare recovery_enroll_v1 against recovery_result_v1 to identify incomplete trials. Never backfill these by replacing an issuer. Repeated transport failures in the instance reader have up to three attempts on different days. Investigate missing days, INCOMPLETE, UNRECORDED, unresolved UNAVAILABLE and CONFLICT receipts.

Discovery uses this and last calendar year's SEC frames. Prioritize productive asset payments, then operating cash flow when a stratum runs low. Ignore amounts, exclude the frozen list of 543 past research issuers and any previous picks or enrollments, hash-order by CIK within each preassigned arm and interleave arms. The accession must match before a supplement can be requested. Only an eligible request reaches the original journal. User traffic and scheduled sampling have different channel identifiers. The sample is enriched for filing structure, not representative of all businesses. Report selection failures, enrollment, clearance and independent judgments separately. Interpret pooled statistics only within this protocol.

The nightly reader also checks eligible interactive cases. It fetches the SEC extracted XML instance independently, matches the issuer, undimensioned periods, USD units, GAAP namespace and tagged values, and records a digest and exceptions per certificate. It never follows a stored arbitrary URL. The underlying disclosure is shared. A corroborated amount cannot establish economic classification, proper authorization or future safety. Successful recoveries with a pending instance check do not enter learning. Conflicting amounts suspend the adaptive routes and new batches. The operator queue exposes receipts alongside public sources. A machine receipt cannot create a verdict or release a held decision. The [study](../research/annual_panel/AUTONOMOUS.md) gives the paired results and limitations.

The initial daily run encountered S-1 registrations in the SEC frames. The worker now checks the exact accession's form and report date before requesting Company Facts. It retains earlier failures. For corroborated capital expenditures, the worker also attempts to match operating cash and capital expenditures against a separate 8-K Item 2.02 exhibit when at least 25 seconds remain. This consumes the same batch request budget. Require one unamended release between period end and annual filing within 95 days, a unique 99.1 exhibit and explicit annual consolidated current and prior columns. Rounded highlights cannot match. A difference holds the observation out of learning. Missing or unreadable optional exhibits leave the XML finding intact. The earnings exhibit comes from the same issuer and cannot adjudicate the decision.
