# FinRisk v0.5.1 candidate

This branch has no release tag or published images. Four archived examples have been replayed and recertified. The historical E4 and E5 research artifacts are unchanged.

## Prediction, comparability and reporting

- [Historical validation](research/annual_panel/README.md) includes the locked predictions, follow-up accessions, label status, bootstrap intervals and missing-outcome sensitivity. Model AUROC was 0.8674 on 267 verified outcomes out of 823 holdout issuers. On the previously exposed 248 scored rows, the comparison was 0.5722 to 0.8464. The score has no decision authority. Probability calibration is withheld.
- Eight SIC reference distributions use 4,850 issuers. Five meet the four-ratio sample floor. A matched holding company can display four FFIEC ratios and the prior year. The snapshot is separate from the six bank rules.
- [Annual architecture](docs/ANNUAL_ARCHITECTURE.md) maps the product boundary. The bilingual view adds a liquidity curve, cohort comparisons, local rank contributions, regulatory capital and direct report navigation. JSON, CSV and PDF exports share the frozen figures.

## Public annual review

Search, inspect, verify and download are the main workflow. The candidate serves a basic report without a model key. The optional model request started from a basic report checks its filing fingerprint before sending excerpts. English and Chinese navigation, issuer suggestions, filing dates, grouped priorities, period comparisons and four recent in-memory reports are available. The [annual decision path](docs/ANNUAL_CHECKS.md#annual-decision) admits verified non-triggers, checks broad industry comparability and recomputes sensitivity to individual evidence. Banks have a six-rule panel and a deposit runoff scenario. The independent E5 gate remains blocked. The interactive liquidity scenario runs locally and leaves every download unchanged.

[Methods and replay](docs/ANNUAL_CHECKS.md) cover 12,000 numeric questions and 2,523 masking trials. One-sided bounds answer 542 additional questions on historical inputs. This is a development comparison. Company-level authorization rates have not been estimated.

Missing inputs, losses with non-positive equity and sign changes have dedicated explanations. The annual and normalization paths withhold totals for conflicting, comparable debt components. The quote check distinguishes May dates from conditional language and checks directional words. PDF parsing can recover separate cells under aligned two-year headers. Complex layouts still need manual review.

Follow the [launch and deployment instructions](docs/ONLINE.md). Test availability with a configured SEC contact. The candidate has no pooled quota service across distributed replicas.

## Evidence lookup check

An offline replay used the 2,000 historical fiscal 2024 records in the E4 development features. Of the 1,841 records with priorities, 822 had a corresponding row for every priority input in the former fixed overview. All 1,841 have those rows in this candidate. Growth uses the underlying row. Changes in turnover days have dedicated rows with closing balances for both years. This measures where an indicator is displayed. It does not measure source accuracy, decision quality or task completion by users.

## Financial evidence

In the [Apple 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/aapl-20260926.htm) and [Home Depot 10-K](https://www.sec.gov/Archives/edgar/data/354950/000162828026019436/hd-20260201.htm), commercial paper is separate from term debt. Amounts below are in USD millions.

| Filing | Term debt | Commercial paper | Total debt | Debt / assets |
| --- | ---: | ---: | ---: | ---: |
| Apple, 2026-09-26 | 78,114 | 1,997 | 80,111 | 19.80% |
| Home Depot, 2026-02-01 | 49,397 | 4,464 | 53,861 | 51.25% |

Annual acquisition and Company Facts normalization use the same derivation. LongTermDebt maps to term_debt. Current maturities are already part of that figure. When standalone short borrowings are reported they take precedence over commercial paper. A missing short balance leaves total debt unresolved. The annual path compares duplicate facts at their disclosed precision and independently verifies a standalone prior filing when needed. A combined restricted cash balance is retained as cash_including_restricted and cannot substitute for cash. Consumers of normalized facts should check for unavailable totals before computing ratios. The frozen bulk research dataset retains its historical definitions.

Searchable PDF rows with unmatched columns require review. Turnover and returns use ending balances as a proxy wherever a prior balance is missing. The evidence graph and metric references now identify the period of each input.

## Review boundaries

The interface puts financial questions, comparative figures and sources first. Public reviews now clear the provider key on every submission. The synthetic workbench and Intel sample report have been regenerated against this candidate. Research tools remain accessible separately. Quote checks reject unsupported amounts and flag negated or conditional risk disclosures conservatively. Lexical checks can miss nuances and may withhold valid statements. Human interpretation remains necessary. Scoring weights, rule thresholds, calibration and E5 authorization policy are unchanged. Corrected inputs and claim checks can change individual scores.
