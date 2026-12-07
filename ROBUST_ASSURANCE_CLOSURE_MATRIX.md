# Acceptance ledger · v0.5 preview

Read with the [report, exact commands, numerical results and limits](FINAL_ROBUST_ASSURANCE_REPORT.md).

| Problem and impact | Change and acceptance evidence | Residual status |
|---|---|---|
| 0c50927 step 5 reversed coverage, overstating feasibility | [Correction](research/robust/THEORY.md), [289-policy oracle](research/robust/oracle.py) and [tests](tests/test_robust.py) agree across 192 cells | PROVED within model, TESTED. Priority NOT_ESTABLISHED |
| Per-law optimization can leak the law | [Shared realization weights](backend/finrisk/assurance/race.py), per-law replay, explicit prediction labels, rejection, paid failure and size limits | IMPLEMENTED, TESTED. Exponential tree, no general population ambiguity guarantee |
| Known-table advantage may disappear after fitting | [447/228 diagnostic](research/robust/results.json), all 45 method cells retained | TESTED. Superiority NOT_ESTABLISHED |
| Reused companies and unknown labels prevent calibration | [Power and ID gate](research/robust/qualification.py), [shadow revocation](backend/finrisk/assurance/shadow.py) | BLOCKED. Zero independent samples and no authenticated live registry |
| Exclusion identities absent | Rechecked 2,683 reachable blobs from fetched refs before edits, raw and CRLF-normalized SHA-256. No target digest in [recovery note](research/v050/E5_DESIGN_NOTE.md). This does not search private backups | BLOCKED. Original bytes, independent provenance, author reconciliation and remaining [freeze gates](research/e5_readiness/BLOCKERS.md) required |
| Cached period can differ from a statement date | [Three original statement checks](research/robust/filings.py) separate issuer and submitter. Apple flagged | TESTED. No full live service, blind review or independent validation |
| Static scoring misses purchase decisions | [Four callback challenges](research/finriskbench/interactive.py), 348 exposed variants | IMPLEMENTED. Private test and external utility BLOCKED |
| E4 scope and visual identity | [Snapshot generator](research/robust/site.py) verifies P1 denominator. Official Guardian from 69cafe6 copied byte-for-byte into frontend build context. SHA-256 cf8b7e8355f2338400f77ebb2a8b26fb4c7ee67ec8f6040837413dbccd71e953. README variants use the original | TESTED locally. Chromium 320, 390, 768, 1024 and 1440 px. All five marks loaded. Corrected 49 px strip overflow at 320. Five labs, three certificates and seven workbench tabs showed zero document overflow on replay. No full WCAG or multi-engine audit |
| Release identity | Baseline Actions 47793604276 and Vercel dpl_5iSGGtMiMCcJekhuyX89AAqDFmAc correspond to 0c50927 only. CI and deployment must be checked on the new commit externally | No formal release, main merge, production calibration, live ingestion or new decision path |
