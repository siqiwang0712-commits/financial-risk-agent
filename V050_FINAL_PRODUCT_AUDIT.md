# FinRisk v0.5 · Online annual review

**Product status · v0.5** · Python, web and OCI source version **0.5.0**. The Vercel function pins [25d1043](https://github.com/siqiwang0712-commits/financial-risk-agent/commit/25d104373ce2009ba6197d82a32b27a149a0a5e1). The stable main branch, old evidence and decision thresholds are unchanged.

## December 7 version alignment

Replayed the 16 identifiers below with saved SEC source documents. Fifteen produced readable reports. The comparison table now omits a prior turnover estimate when opening balances are missing. Both example PDFs fit four pages and retain the original certificate digests. The browser checks all four downloads and matches the certificate identity before displaying a live report. Tests cover fragmented UTF-8, incomplete streams, mismatched certificates and misplaced keys. The installed wheel reported package and API version 0.5.0 and verified a decision outside the checkout. The documentation check covered 120 Markdown files.

The live billing evidence below belongs to the earlier deployment. This update reuses the saved analysis and does not authorize another paid request.

## Workflow

Open [Analyze](https://financial-risk-agent.vercel.app/analyze), select OpenAI or DeepSeek, enter that provider's key and a company, and choose a year end or the latest annual filing. A same-origin Python function streams progress and returns four downloads in the initiating response. No tenant, account, model secret in deployment settings or public report store is required. [Deployment and limits](docs/ONLINE.md).

## Source checks

Downloaded SEC Submissions, Company Facts and original annual documents for 16 issuer identifiers. Replayed 15 through the agent and PDF renderer. Checked current ratio and net margin against their inputs where available. 676 of 677 selected observations matched the original Inline XBRL concept, amount, unit, consolidated context, issuer and period. The unmatched observation stayed unverified. The old Google identifier 1288776 had no compatible annual USD observations. Tesla had a separate amendment. These are engineering checks without a paid provider, not a validation cohort.

| Period ended | Company | Core metrics out of 22 | Final |
|---|---|---:|---|
| 2026-09-26 | Apple | 20 | REVIEW |
| 2026-06-30 | Microsoft | 20 | REVIEW |
| 2026-06-30 | Procter & Gamble | 20 | REVIEW |
| 2025-12-31 | 3M | 21 | REVIEW |
| 2026-08-30 | Costco | 19 | REVIEW |
| 2026-02-01 | Home Depot | 18 | REVIEW |
| 2025-12-31 | Amazon | 17 | REVIEW |
| 2025-12-31 | Alphabet | 17 | ABSTAIN |
| 2025-12-31 | Tesla | 17 | ABSTAIN |
| 2026-01-31 | Walmart | 16 | REVIEW |
| 2025-12-31 | Coca-Cola | 15 | REVIEW |
| 2025-12-31 | Meta | 14 | ABSTAIN |
| 2025-12-31 | Ford | 12 | REVIEW |
| 2025-12-31 | Exxon Mobil | 11 | REVIEW |
| 2025-12-31 | JPMorgan Chase | 5 | REVIEW |

The denominator excludes eight growth fields and retains all 22 base metrics, including metrics of limited relevance to banks. Four companies reached 90%. No universal coverage claim is supported.

## Published reports

[Apple](https://financial-risk-agent.vercel.app/examples) matched 58 of 58 observations across two years. Operating cash flow of $145.097bn less capital spending of $9.041bn left $136.056bn. Current assets of $173.857bn and current liabilities of $169.915bn imply a 1.0232 ratio. LIQ_002 triggered. The Beneish screen returned -2.5113 and the Piotroski-style proxy 9. The uncalibrated policy withheld PASS and required REVIEW. Home Depot showed a 17.6% fall in operating cash flow. Its final action was REVIEW. Both reports include filing excerpts without model interpretation. No policy or research thresholds were changed.

## Earlier deployment verification · web fe939a7, Python bccc00b

- Vercel project prj_vDHBWWNLnLa37F02zrpDnw4WhhMk. The first Python preview could not locate policy assets. Rebuilt the wheel and verified Python 3.12 startup on the working preview dpl_CvNM5pYRsXWku1EC1XPZieYTj7Fw. Chromium submitted AAPL there with an invalid test credential and received the partial financial report. The earlier preview also served both examples and all four file formats at desktop and mobile widths.
- Python 3.12 with PostgreSQL 16 passed 993 tests with the four slow simulations deselected, 91.91% runtime coverage. A separate full run launched during edits passed the slow tests but saw a changed identity manifest. The isolated identity rerun and final historical verification passed. Python 3.11 passed 975 tests with 15 database skips and subsequently all seven new gateway and sample tests. Frontend lint, typecheck, 42 tests, production build, Ruff, migration, E4 verification, v0.4.2 historical checks, v0.5 certificate replays and development frontier checks passed.
- The synchronous route has no saved task recovery. Browser cancellation cannot recall a dispatched model request. Throttling and duplicate protection are local to each worker. No multi-region load or live two-customer billing test was run. OpenAI was tested with an injected transport only. Scanned documents, private submissions and quarterly filings remain outside the public form.
- Production deployment dpl_FvFqNh9VWnfsonxDXJEZYxrP8UnF was verified on financial-risk-agent.vercel.app against fe939a7. On 2026-12-07 Chromium loaded the home page, switched between examples, downloaded all four sample files, and entered AAPL on /analyze. The one authorized live deepseek-flash request returned 6,717 reported tokens and three verified quotes from blocks 9, 23 and 24. The result was REVIEW with 20/22 indicators. All 30 CSV rows matched the JSON, the six-page PDF opened and the downloaded certificate matched the policy and frozen record. [Offline verifier](scripts/verify_online.py) also rejected a changed block. A second browser session using an invalid credential returned separate Microsoft and Apple records, cleared the retained key and exercised cancellation.
- [GitHub Actions for the production revision](https://github.com/siqiwang0712-commits/financial-risk-agent/actions/runs/47845967687) passed all four jobs, including both full Python suites with PostgreSQL and the coverage gate, frontend and Docker smoke. Chromium checked /, /analyze, /examples, /research, /developers, /certificates, /workbench and /status on production at widths 320, 375, 768, 1024 and 1440. All returned 200 with no document-level horizontal overflow.
