# Evidence recovery on the annual panel

[53 issuer decisions](followup.csv) · [334 action observations](attempts.csv) · [Narrative anchors](notes.csv) · [Measured costs and scores](../../frontend/lib/followup.json) · [43 paired screens](ceiling.csv)

## Three distinct questions

1. Can an additional filing settle more of the historical deterioration endpoint? We kept the original labels frozen and obtained three further **conditional** classifications among the 34 targeted issuers.
2. Which filing pair should be read first? History favored cash flows when both actions were available. The learned order matched the cash-first baseline. We have no evidence here that it beats that baseline.
3. Can the annual screen exclude an alert with a missing debt amount? On a separate, deliberately selected sample of 43 filings, the liability ceiling reduced REVIEW from 25 to 20. The annual screen and the future deterioration endpoint answer different questions.

## What changed for the 53 issuers

We reopened the 34 NEED_FACTS and 19 CHECK_ASSUMPTIONS records from the [disagreement audit](REVIEW.md). The 77 timing and availability exclusions remain in place. We recovered eight additional conditions across six of the 34. Under the same two-adverse or four-negative composite, three now have conditional outcomes.

| CIK | Evidence | Conditional result |
|---|---|---|
| 0001091596 | [2024](https://www.sec.gov/Archives/edgar/data/1091596/000143774925010379/aurx20241231_10k.htm) and [2025](https://www.sec.gov/Archives/edgar/data/1091596/000143774926010360/aurx20251231_10k.htm) annual contract revenue including assessed tax rose from USD 1,365,173 to 3,313,509. Both years must measure comparable sales. | NON_EVENT |
| 0001553788 | Annual Revenues fell from USD 4,155,208 to 73,066. Reported operating flows were negative for six and nine months. This requires nonnegative capital payments and comparable revenue scope. | EVENT |
| 0001718939 | Prior noncurrent debt supplies a floor and next-year liabilities a ceiling. The resulting upper limit on the increase is 9.8445 percentage points, just below 10. Confirm the carrying-value definition before relying on this narrow margin. | NON_EVENT |

The remaining **31** have 27 open debt changes, 14 revenue gaps and three cash-flow questions, with overlap. Eighteen have one open condition. The evidence ledger names the next check. Six narratives indicate a zero base. A percentage decline is undefined in that situation. A product-sales disclaimer alone cannot establish zero total revenue. For 0001807887 the borrowing statement and the overdue related-party note need reconciliation. For 0001816581 the year-end statement about debt merits scope confirmation. Text leads and the stronger trade-payables exclusion are recorded separately and never supply numeric inputs.

All three additional conditional outcomes belong to the logistic-only group. Extending the earlier scenario changes the hit difference (trees minus logistic) from +6 to +5. The remaining unknown counts are 54 and 54, giving a worst-case range of −49 to +59. Neither ranking wins conclusively.

### Checking the 19 assumptions

The original Q1 and H1 operating amounts matched the primary filings in all 18 cash cases. We checked units, consolidated contexts, periods, reported capital payments and rounding precision. Seventeen also have a negative standalone Q2 operating flow. For **0002057381** it was positive USD 9,368 (−60,126 less −69,494). Only cumulative signs support that classification. For 0001497649 both periods were filed the same day. Their period order gives no separate information arrival. Absent payments remain unknown and the inference still assumes nonnegative payments.

For **0001826660** both balance sheets reconciled. Closing liabilities of USD 3,243,571 on USD 140,637,048 of assets cap the closing ratio near 2.31%. A ten-point increase is impossible under the stated nonnegative carrying-debt assumption. Original filing evidence corroborates the source amounts. Independent human adjudication and prospective outcome validation remain outstanding.

## Learning a request order

The [primary observations](primary.json.gz) contain 667 distinct SEC filings, 1,460,384,159 downloaded bytes. They preserve URL, SHA-256, measured HTTP elapsed milliseconds, frequency, issuer, period and selected consolidated USD amounts with context IDs and precision. The pinned SEC archives anchor submission metadata. The [extractor](primary.py) rejects unrelated entities and segments and reconciles repeated amounts by their disclosed precision. A source without usable evidence still counts as an attempt. Costs exclude deliberate pacing between requests. They reflect one download environment and include no estimate of human time. Totals sum per-action latencies and can reuse a document. They do not measure elapsed batch time.

The [study](followup.py) starts from all 220 naturally unresolved condition vectors in the historical holdout. This is a post hoc experiment on historical filings. The requests were measured during this investigation. No production action log was available. Scores and model membership do not enter the acquisition rule.

* ANNUAL examines the baseline and next annual filing. Fiscal years must be comparable and tag ambiguities block the affected condition. For debt, require reconciled balance sheets and use the largest unambiguous borrowing component as a lower bound. Overlapping components are never summed. Require strict separation from the threshold across the interval.
* CASH examines adjacent cumulative quarterly statements with the same start. When a capital payment is missing, only a negative operating flow can prove a negative sign under the additional assumption. Missing expenditure never becomes zero.
* A useful response settles at least one previously unknown condition. Gain counts reaching either conditional endpoint from the locked vector with that action alone. Every eligible action is observed, including failures. Each action costs the sum of its two file times.
* The 167 development issuers include 72 with both actions. Only these 72 paired observations per action fit the ranking. We group by zero or one previously adverse condition. The remaining 95 have no alternative to compare. All 53 targeted issuers are excluded from fitting. They were already studied in the prior audit, so this is an issuer-disjoint retrospective check with known cases.

The shared [scorer](../../backend/finrisk/recovery_policy.py) maximizes smoothed expected utility. For n attempts, s useful responses, g gains and c summed costs capped at 5,000 ms per attempt, the score is `(1000(s+2) + 4000(g+1) − (c+2000)/5) / (n+4)`. This adds four prior observations, with two successes, one gain and 500 ms average cost. The utility weights are design choices. The estimate captures neither causal accuracy nor a globally optimal acquisition policy.

| First choice when both are available | Useful first actions / 53 | Conditional endpoints / 53 | First-action cost | Actions to stop | Cost to stop |
|---|---:|---:|---:|---:|---:|
| Annual | 13 | 4 | 65.391 s | 94 | 104.604 s |
| Cash | 42 | 20 | 54.503 s | 78 | 86.497 s |
| Learned | 42 | 20 | 54.503 s | 78 | 86.497 s |

Among the 42 with a choice, 17 first actions settled the composite under the learned policy and one under annual-first. With up to two actions, stop once the composite is determined. All orders recover the same 22 conditional endpoints. The study ran all 95 available actions for the 53 cases to measure alternatives. Savings are simulated from these observations. The `first` and `next` columns replay that initial schedule. The `follow_up` field describes the outstanding work after checking both sources.

## Paired annual screening

The [separate comparison](ceiling.py) uses every 10-K matching a fixed technical filter in SEC 2026 Q1. SIC 2000–3999, missing term and long-term debt in the bulk extract, a reconciled balance sheet, total liabilities below half of assets, a single open leverage check and five clear bulk checks. The actual screen then uses SEC Company Facts and the original Inline XBRL, so additional issues can surface. The [frozen inputs](screen_inputs.json.gz) retain those source references. The two executions differ only by the enabled balance proof. All 86 certificates must verify and triggered rules must be identical within each pair.

| Before | PASS after | REVIEW after | ABSTAIN after |
|---|---:|---:|---:|
| PASS | 1 | 0 | 0 |
| REVIEW | 6 | 19 | 0 |
| ABSTAIN | 11 | 1 | 5 |

REVIEW fell from 58.1% to 46.5% in this selected sample. One previously unscorable case now requires review. For all 17 additional PASS results, individually withdrawing verification of any of the four required balance facts removes PASS. The exact debt metric stays null. Other authorization blockers remain effective. This experiment tests logical sufficiency, preserved signals and sensitivity. It cannot estimate a population review rate, false-clearance rate or real-world losses. No Company Concept attempts occurred in this 43-case sample. The reduction is attributable to the balance proof.

## Reproduction

From the repository root with the development dependencies installed, run the two offline checks that CI uses.

```sh
python -m research.annual_panel.followup
python -m research.annual_panel.ceiling
```

To verify source extraction as well, use the nine original [quarterly archives](sources.json) covering 2024 Q3 to 2026 Q3, plus the primary documents named `<accession>.htm` from the pinned URLs. Preserve the original measured costs. These commands neither contact SEC nor require credentials.

```sh
python -m research.annual_panel.followup --sources /path/to/archives /path/to/html
python -m research.annual_panel.ceiling --archive /path/to/archives/2026q1.zip
```
