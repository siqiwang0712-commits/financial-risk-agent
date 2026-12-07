# FinRisk v0.5 private workspace audit

Baseline `cf025ca` on preview/v0.5-statistical-assurance. Stable package and main remain v0.4.2. This is a Level 1 research preview. The public site has no private upload capability.

## Verified workflow

- [Local operator](docs/WORKSPACE.md) provisions a tenant, server-side credentials and individual login codes. One OpenAI key configures optional excerpt review. PostgreSQL, an SEC contact for live access, authorized file handling, backups and access provisioning remain operator responsibilities. No external provider key was used for qualification.
- [Workspace](backend/finrisk/workspace.py) calls the existing agent and pipeline. It binds recurring SEC identities to tenant and CIK. User-confirmed PDF identities are separate. Existing arbitrary entity names are never silently merged. The service rechecks scoped snapshot hashes, bundle and assurance before each report download. Research mechanisms retain their previous authority.
- A local analyst signed in, submitted AAPL, downloaded PDF, CSV and both JSON files, requested review and submitted a searchable test PDF. A second principal opened a case and added findings. The saved record reopened after restart. The private browser run used a migrated PostgreSQL database and production Next build. A separate [SDK](backend/finrisk/client.py) run used one FinRisk key. AAPL 2021 flagged the date mismatch. AAPL 2023 yielded 2 of 22 metrics, a current ratio of 0.988012 and ABSTAIN. These exposed historical records cannot establish validation.
- [Tests](tests/test_workspace.py) exercise tenant isolation, role rejection, accession and period filters, replayed requests, PDF parsing, export consistency, provider error handling and the SDK. [Session tests](frontend/test/session.test.mjs) cover foreign origins, cookie tampering, membership and the public-host boundary.

## Measured change

| Measure | Baseline | Candidate |
|---|---:|---:|
| Required API key and entity fields in staff upload form | 2 | 0 |
| Primary internal navigation links | 8 | 3 |
| Runtime / optional research dependencies | 7 / 4 | 7 / 4 |
| First-load JavaScript at /workbench | 134 kB | 139 kB |
| Frontend tests | 41 | 42 |

The old intake component was disconnected. Its form comparison does not measure actual staff time saved. The private path now has four stages, selection, confirmation, analysis and review. No new service or package dependency was required. One local cached SDK call took 0.62 seconds. No comparative runtime, image-size or user-efficiency claim is supported.

## Qualification and limits

Local checks passed for 12 workspace tests, Ruff, npm clean install, lint, typecheck, frontend tests, production build, repeated PostgreSQL migration, historical verification and three saved preview replays. Chromium exercised nine public routes at nine widths and the private report at four widths. Automated checks do not establish full accessibility compliance. The final [CI run](https://github.com/siqiwang0712-commits/financial-risk-agent/actions) and Vercel source identity must be matched to the commit before promotion. The pre-change rollback target is dpl_7GnwCkMxSn8fBGVaTHc6mnyMoV7r.

Live SEC and hosted-model acceptance, scanned filings, full quarterly contexts, SSO, multi-replica job coordination, hard tenant spending quotas and independent calibration remain open. The automatic Compose database startup needs a Docker host. The local run used a dedicated PostgreSQL instance. The API returns synchronous results and offers cancellation on disconnect. In-flight work is limited per process. A stage timeout can still discard unfinished calculations. The client never repeats an uncertain charge automatically. Review is limited to same-tenant records and existing verified evidence. E5 remains blocked. No frozen research artifact or historical outcome was revised.
