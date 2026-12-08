# API Reference

## v0.6 personal website

The [online gateway](ONLINE.md) requires same-origin JSON and a session cookie. Send `POST /api/account` with an `op` field.

| Operation | Additional fields |
| --- | --- |
| signup | username, password, consent set to true |
| login | username, password |
| recover | username, recovery, new password in password |
| password | current, password |
| delete-account | current |
| session, logout, export | none |
| watch, unwatch | symbol |
| get, remove, cancel | id of an owned job |

`GET /api/online` checks runtime readiness. Separately test the account route for database availability. Authenticated `POST /api/online` accepts company, year (integer or null), provider (openai or deepseek) and key. Send a fresh UUIDv4 in `Idempotency-Key`. Read NDJSON until files or an error. A failed PDF can leave other formats available.

In schema 0.6.0 read risk_assessment, assessment_status, risk_dimensions, evidence and assurance separately. assessment_confidence contains stability, as_of and critical_gaps. risk_assessment.policy identifies the score version. investigation includes before/after score ranges and industry_analysis.research records the verification budget and stop reason. filing.updates carries separate quarterly balances or recent event identifiers. The nested assessment retains the historical workflow. The routes below describe the separate private FastAPI service.

## v0.5 private workspace

Use one member-specific FinRisk credential in X-API-Key. The [workspace guide](WORKSPACE.md) covers installation, data transfer and the SDK. The stable endpoints below remain available.

| Method and path | Contract |
|---|---|
| GET /api/v1/workspace | Role, member, source configuration and tenant report index |
| POST /api/v1/analyses | Exactly one of company, ticker or cik. Optional fiscal_year, accession, mode complete and source sec (default) or cache |
| POST /api/v1/documents/analyze | Multipart workspace=true, company, fiscal_year and file. Omit entity_id in this mode |
| GET /api/v1/analyses/{snapshot_id} | Verified record with management, assessment, inputs and certificate |
| GET /api/v1/analyses/{snapshot_id}/{kind} | pdf, csv, json or certificate attachment |
| POST /api/v1/enterprise/risk-cases/{case_id}/comments | Reviewer finding in text, up to 2,000 characters |

The analysis POSTs are synchronous. Optional Idempotency-Key takes 12–100 letters, digits, hyphens or underscores. The service scopes completed executions to the actor and tenant. A changed request under the same key returns 409. Investigate a 409 on download as an integrity or policy mismatch. A 422 can indicate an ambiguous issuer or unsupported filing. A 429 indicates concurrency or rate limits. Check saved reports after a timeout before retrying.

## v0.5 decision contract

Every assessment keeps calculation and authorization separate:

| Field | Meaning |
|---|---|
| `overall_score` / `risk_score` | heuristic risk index; not a probability |
| `risk_level` / `risk_severity` | severity derived by prediction components |
| `proposed_decision` | proposal from fusion and Agent/failure review |
| `assurance` | typed `AssuranceResult`; evidence, fragility, validity and policy |
| `final_decision` | disposition authorized by the Assurance Runtime |
| `decision_certificate` | content-hashed proposal, assurance, final decision and replay record |

`confidence` is a legacy evidence-quality index. `reliability` is `null` while
`UNCALIBRATED`, and no field is a probability of bankruptcy, default or correctness.
The default admission policy is `HEURISTIC_POLICY`; automation remains withheld.
`RESTRICTED`, `REVIEW` and `ABSTAIN` are not positive automated approvals.
A valid content hash is necessary but not sufficient: strict Assurance semantics
reject contradictory evidence counts/states, policy identities and decision transitions.
Empty source paths do not count as verified, exact material duplicates count once,
and verified paths require source IDs. Certificates bind evidence paths and key
decision state; their hashes provide integrity, **not issuer authentication**.
Stable Assurance reason codes include `INSUFFICIENT_VERIFIED_EVIDENCE`,
`EVIDENCE_FRAGILITY_HIGH`, `OUTSIDE_VALIDATED_DISTRIBUTION`,
`ASSURANCE_POLICY_UNCALIBRATED`, `REPORTING_OBSERVABILITY_ANOMALY` and
`HIGH_MODEL_DISAGREEMENT`.

## Authentication and tenancy

The liveness, readiness and frozen public-pilot routes are unauthenticated. Analysis and
enterprise routes require an `X-API-Key` unless noted otherwise. Authenticated requests
are rate-limited per tenant and user.

Enterprise identity, organization and role are resolved from the server-side credential
record. Caller-supplied organization or role headers are not trusted. API keys are shown
only when issued and are stored as hashes server-side.

`POST /api/v1/enterprise/organizations` is the first-run exception: it creates an
organization and returns the first ADMIN key. The route is disabled unless
`FINRISK_ENABLE_ORG_BOOTSTRAP=1`; in production it also requires a matching
`X-Bootstrap-Token`. Disable bootstrap and clear the token immediately after provisioning.

## Health and public data

| Method and path | Purpose |
|---|---|
| `GET /health/live` | Process liveness. It deliberately does not touch the database. |
| `GET /health/ready` | Datastore reachability, credential acceptance and required schema sentinels. |
| `GET /health` | Compatibility alias for readiness; omitted from the OpenAPI schema. |
| `GET /api/v1/public-pilot` | Frozen v0.3.0 public-pilot rows served from a checked-in artifact. |

Readiness proves that the required database objects are present, not that every column,
constraint and index matches the migrations. Use `scripts/validate_postgres_migration.py`
for full migration validation.

## Analysis routes

All routes in this table require `X-API-Key`.

| Method and path | Purpose |
|---|---|
| `POST /api/v1/assess` | Assess normalized current/prior financial data and optional page text through the shared deterministic pipeline. |
| `POST /api/v1/agent/assess` | Run the full Agent workflow over the same input contract. |
| `POST /api/v1/documents/analyze` | Validate and analyze an uploaded PDF. |
| `POST /api/v1/xbrl/normalize` | Normalize SEC Company Facts while retaining provenance. |

The default narrative provider is deterministic and offline. To use the
schema-constrained hosted provider, copy `.env.example`, set
`FINRISK_LLM_PROVIDER=openai`, configure `OPENAI_API_KEY` (preferably through
`OPENAI_API_KEY_FILE` for a deployment), and set explicit model pricing when cost
estimates are required. Tests do not require a live provider.

### Current request examples and response locations

Use a locally issued development key in `FINRISK_API_KEY`; no real credential belongs
in the example. This deliberately incomplete synthetic input exercises missing-data
handling, not a verified real-company opinion:

```bash
curl --fail-with-body http://localhost:8000/api/v1/assess \
  -H "X-API-Key: ${FINRISK_API_KEY}" -H "Content-Type: application/json" \
  --data '{"company":"Synthetic example","fiscal_year":2025,"current":{"cash":100},"pages":{}}'
```

| Route | Proposal / Assurance / final / certificate locations |
|---|---|
| `/api/v1/assess` | Top-level `proposed_decision`, `assurance`, `final_decision`, `decision_certificate` |
| `/api/v1/agent/assess` | Agent state: `proposed_decision`, `assurance`, `assessment.final_decision`, `decision_certificate`; legacy top-level `decision` mirrors the authorized result after Assurance |
| `/api/v1/documents/analyze` | Assessment fields at top level, plus `agent` execution metadata |

Within Agent `decision_trace`, legacy `decision`, `initial_fusion_decision` and
`failure_aware_decision` describe proposals, not final authority. Fusion, temporal and
selective-policy `decision` aliases are also proposals. Do not infer authorization
from a legacy field name, a high score, a quoted source or HTTP 200 alone. Consumers
must retain the complete Assurance/certificate state, policy version/hash, evidence
IDs/state/coverage, fragility, calibration status and automation eligibility. Partial
example snippets are not independently verifiable certificates.

For an actual PDF with an existing tenant-owned entity:

```bash
curl --fail-with-body http://localhost:8000/api/v1/documents/analyze \
  -H "X-API-Key: ${FINRISK_API_KEY}" \
  -F "company=Synthetic upload" -F "fiscal_year=2025" \
  -F "entity_id=${FINRISK_ENTITY_ID}" -F "file=@/path/to/report.pdf;type=application/pdf"
```

Do not manually set multipart `Content-Type`; curl must generate its framing boundary.
Rejected or incomplete analysis remains an error; a sample response must not replace it.

### PDF upload and process boundary

API-key admission precedes multipart parsing. The encoded request is limited to the
configured file ceiling plus 64 KiB of framing, counting all parts and measured bytes
even without an accurate `Content-Length` (`413` on excess). Body reads have a
30-second total budget (`408`); at most two upload/analysis requests run concurrently
per API process (`503` with `Retry-After` when full). The exact-limit PDF remains
accepted with normal framing; the per-file ceiling is still checked separately.

PDF uploads validate their magic bytes and the configured limits:

- `FINRISK_MAX_UPLOAD_BYTES`
- `FINRISK_MAX_PDF_PAGES`
- `FINRISK_MAX_EXTRACTED_CHARS`
- `FINRISK_ANALYSIS_TIMEOUT_SECONDS`

The historical `FINRISK_MAX_UPLOAD_MB` variable is still honored when the byte-based
setting is absent. Invalid, encrypted, oversized or timed-out documents fail closed and
temporary files are removed.

Opening, page counting, page-text scanning and analysis run in killable child processes
in every environment. A timeout therefore terminates the expensive work instead of
returning while that work continues on the async event loop. Internet-facing deployment
still requires production identity, malware scanning, distributed workers for scale and
operational validation.

## Enterprise routes

The prefix for every route below is `/api/v1/enterprise`. Except for organization
bootstrap, all require `X-API-Key` and are scoped to the authenticated organization.

### Organizations and entities

| Method and path | Purpose |
|---|---|
| `POST /organizations` | First-run provisioning; returns the initial ADMIN key. |
| `POST /entities` | Register a tenant-owned entity. |
| `GET /overview` | Return the organization's portfolio roll-up. |

### Risk cases

| Method and path | Purpose |
|---|---|
| `POST /risk-cases` | Create a case from a server-held analysis snapshot. |
| `GET /risk-cases` | List cases in the authenticated organization. |
| `POST /risk-cases/{case_id}/transition` | Apply a permitted lifecycle transition. |
| `POST /risk-cases/{case_id}/override` | Record a reason-required human override while preserving the original decision. |
| `POST /risk-cases/{case_id}/actions` | Add an owned mitigation action and due date. |
| `POST /risk-cases/{case_id}/resolution-evidence` | Attach evidence required for resolution. |
| `POST /risk-cases/{case_id}/reopen` | Reopen an accepted or resolved case with actor, reason and timestamp. |

Risk cases cannot be created from arbitrary caller claims: material fields are derived
from a server-held snapshot. Accepted and resolved terminal states require a verified
decision path, and every mutation emits an append-only audit event.

### Policies, snapshots and audit

| Method and path | Purpose |
|---|---|
| `POST /policies` | Create versioned KRI thresholds. |
| `POST /policies/{policy_id}/evaluate` | Evaluate stored thresholds against supplied metrics. |
| `POST /snapshots` | Import a snapshot only while bootstrap/import is explicitly enabled; caller-asserted verified paths are rejected. |
| `POST /snapshots/{snapshot_id}/replay-diff` | Compare a replayed output with the immutable historical snapshot. |
| `GET /audit-events` | Return the tenant's append-only audit trail. |

Replay creates a comparison; it does not overwrite the historical decision.

### Temporal risk, applicability and decision support

| Method and path | Purpose |
|---|---|
| `POST /entities/{entity_id}/risk-snapshots` | Store a tenant-scoped historical risk proposal snapshot. |
| `GET /entities/{entity_id}/risk-timeline` | Return ordered risk proposal states and comparable deltas. |
| `POST /applicability` | Evaluate traditional-model applicability for an industry and fact set. |
| `POST /selective-decision` | Evaluate legacy selective-policy eligibility. It returns a proposal/recommendation, `final_decision: null` and `authorized: false`. |
| `POST /fusion` | Run a supported transparent fusion strategy and return `proposed_decision`; it has no final authority. |
| `POST /scenarios` | Compare deterministic stress shocks with a supplied baseline. |

These endpoints expose explicit tools; they do not silently alter the one-shot assessment
contract and cannot bypass `AssuranceEngine`. Unknown fusion methods, unknown scenario shocks and non-computable scenarios
are rejected rather than guessed.

The temporal snapshot contract retains `decision` as a v0.3 storage-compatible alias for
`proposed_decision`; it returns `decision_semantics: LEGACY_ALIAS_FOR_PROPOSED_DECISION`
and `final_decision: null`. An authorized final decision is available only in an
assessment's verified `AssuranceResult` and Decision Certificate.

`assurance.distribution_validity.reference_scope` is either
`DEVELOPMENT_REFERENCE_ONLY`, `VALIDATED_EXTERNAL`, or `null`. The checked-in synthetic
profile uses the first value and must not be interpreted as external validation.

## Errors and correlation

Direct non-PDF requests also have a measured 50 MiB default ceiling
(`FINRISK_MAX_REQUEST_BYTES`), a 30-second read budget and two concurrent admission
slots per API process. These are separate from the PDF limits above. Time budgets
must be finite and positive. Worker cancellation/timeout triggers TERM/KILL and join;
incomplete or oversized worker results are rejected. These processes are **not**
native-code security sandboxes. Reverse-proxy and aggregate deployment quotas remain
necessary.

Failures use a JSON `detail` body and include `X-Correlation-Id`. Middleware-generated
`500` and `503` responses also include a `correlation_id` field in the body. A datastore
outage produces a controlled `503` with `Retry-After`; rate-limiter store failure also
fails closed.

Validation errors return `422` with a JSON-serializable error body instead of becoming a
`500`. The current API does not yet provide a common response envelope or stable
machine-readable error codes, so a single `422` status covers several distinct rejection
reasons.

## Deployment boundary

The API surface is implemented and tested as a research prototype. Production identity,
malware scanning, distributed job execution, externally operated PostgreSQL, object
storage, telemetry operations and regulatory validation are not established. See
[Decision-grade controls](decision_grade_controls.md),
[Container release and deployment](CONTAINER_RELEASE.md), and
[Project Status](../PROJECT_STATUS.md).
