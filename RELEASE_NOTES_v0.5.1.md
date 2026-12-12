# FinRisk v0.5.1 candidate

This branch has no release tag or published images. The Apple and Home Depot samples, their certificates and historical research outputs retain their original runtime identities.

## Financial evidence

In the [Apple 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/aapl-20260926.htm) and [Home Depot 10-K](https://www.sec.gov/Archives/edgar/data/354950/000162828026019436/hd-20260201.htm), commercial paper is separate from term debt. Amounts below are in USD millions.

| Filing | Term debt | Commercial paper | Total debt | Debt / assets |
| --- | ---: | ---: | ---: | ---: |
| Apple, 2026-09-26 | 78,114 | 1,997 | 80,111 | 19.80% |
| Home Depot, 2026-02-01 | 49,397 | 4,464 | 53,861 | 51.25% |

Annual acquisition and Company Facts normalization use the same derivation. LongTermDebt maps to term_debt. Current maturities are already part of that figure. When standalone short borrowings are reported they take precedence over commercial paper. A combined restricted cash balance is retained as cash_including_restricted and cannot substitute for cash. Consumers of normalized facts should check for unavailable totals before computing ratios. The frozen bulk research dataset retains its historical definitions.

Searchable PDF rows with unmatched columns require review. Turnover and returns use ending balances as a proxy wherever a prior balance is missing. The evidence graph and metric references now identify the period of each input.

## Review boundaries

The interface puts financial questions, comparative figures and sources first. Public reviews now clear the provider key on every submission. The synthetic workbench and Intel sample report have been regenerated against this candidate. Research tools remain accessible separately. Quote checks reject unsupported amounts and flag negated or conditional risk disclosures conservatively. Lexical checks can miss nuances and may withhold valid statements. Human interpretation remains necessary. Scoring weights, rule thresholds, calibration and E5 authorization policy are unchanged. Corrected inputs and claim checks can change individual scores.
