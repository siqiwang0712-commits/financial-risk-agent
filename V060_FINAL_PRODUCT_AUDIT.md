# FinRisk v0.6.0 — Financial Decision Intelligence

8 December 2026 · development preview · no release commit or production promotion

## Revisions and deployment

- Stable main and v0.5.0 baseline c5440370afead26a923321f130b456342194133a. Production dpl_CJ8mno1Z3enaAuBdpobFMp9Gsqif was left in place.
- Application 7067fc4e0dadef0fa494b72171e94d7eb226a610 pins the Python package at f2e22600c1f42d93e5f24a9a9775bc78b84f1b67. Tested Vercel Preview dpl_Axak9YKH9Cy3zqJmPDJFsAagFYzA. The subsequent documentation and test revision does not change the deployed application logic.
- [Architecture review](docs/V060_ARCHITECTURE.md) explains the rule ledger, industry selection, bounded disclosure search, scenario calculations and separation of risk from automation authority. The website and exports now read a common assessment. The v0.5 workflow and certificate verification remain available. Enterprise authentication remains separate. No historical research module was removed.

## Financial replay

[Paired data](benchmarks/paired.csv) lists every company, SEC accession, source, profile and ablation. The original 15-company workflow replay produced 12 REVIEW and 3 ABSTAIN. In the expanded panel, 108 current ticker lookups supplied annual data. XOM used the prior Exxon Mobil issuer CIK 0000034088 because its successor lacked a 10-K. Both engines used the same annual inputs for all 109 rows.

| Measure | Observed |
| --- | --- |
| v0.5 authorization | 71 REVIEW, 38 ABSTAIN |
| v0.6 observed risk | 16 very low, 29 low, 46 moderate, 1 high, 0 critical |
| Rated reports | 92/109 (84.4%), below the 95% target |
| Insufficient support | 17 banking or insurance cases |
| CLEAR checks | 2,222 |
| Selected amounts matching inline evidence | 4,276/4,360 (98.1%) |
| Ratings changed when removing disclosure search / using generic profiles / allowing unverified inputs | 0 / 14 / 1 |

Inline agreement measures consistency within SEC sources. Independent financial accuracy, event recall, false positives, false lows, human review and statistical calibration remain unmeasured. The interval describes missing-input sensitivity. Ratings can change with additional evidence. The baseline workflow actions and new risk ratings answer different questions.

[Public examples](frontend/public/examples) cover Apple, Microsoft, Alphabet, Amazon, NVIDIA, Walmart, Home Depot, Ford, Exxon Mobil and JPMorgan Chase. Apple scored 20.9 (LOW), Ford 54.4 (MODERATE), and JPMorgan remained UNDETERMINED. These are deterministic runs without paid model review.

## Verification and open gates

- Local PostgreSQL migration and owner-isolation tests, 1,002 tests passed with 4 slow tests deselected and 91.46% coverage before expanding the export checks. All ten report sets subsequently passed PDF, CSV, JSON and certificate checks. Frontend lint, type checking, 44 tests, production build and local research replay passed. [Application CI](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/runs/47967491627) records the remote job outcomes.
- Local mobile Chromium exercised username signup, watchlist, Apple analysis with an invalid provider credential, four downloads, logout, login, history persistence and account deletion. Email and SMTP are outside this version. Recovery uses a code. Database ownership checks run in the service layer. No independent security audit was performed.
- Protected preview at 390 px opened all ten examples and downloaded all four JPMorgan files. Signup returned storage unavailable. Configure or repair the preview PostgreSQL connection per the [deployment guide](docs/ONLINE.md), then retest two accounts, recovery, cancellation and deletion remotely. The precise database failure is unconfirmed.
- No valid new OpenAI or DeepSeek key was used. Paid integrations, direct model comparisons, cost and factuality remain unverified. The investigator ranks filing passages with a bounded model call. Cross-request resumption of a paid call, quarterly and current-event ingestion, financial-sector scoring and independent outcome labels remain outstanding.
