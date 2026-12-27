# Autonomous collection and independent amount checks

[Production protocol](../../docs/ANNUAL_ARCHITECTURE.md#autonomous-sec-collection) · [Instance receipts](instance_checks.csv) · [Sixteen later filings](updates.json)

## Frozen historical comparison

We re-fetched all 70 extracted XBRL instances for the 70 successful supplement acquisitions in the [extension](EXTENSION.md). The separate XML parser confirmed 973 field matches. Three filings included secondary rounded observations. The finest reported value must match exactly and each coarser amount must differ by less than half its reporting unit. Both new clearances passed the XML comparison. SEC rendered statements, inline filings and extracted XML can share a tagging error. These checks supply zero prospective verdicts.

A new versioned proof uses only the current USD cash and cash equivalents balance plus net current trade receivables. Both must be positive, verified, disjoint from inventory and together within verified current assets. Their sum divided by verified positive current liabilities must strictly exceed 0.75. The whole possible ratio interval must also fit the frozen peer range before admission. Broader restricted cash and notes or loans do not qualify. No inventory is filled and the exact quick ratio remains missing. Old contexts retain their previous behavior.

Of the 70 frozen inputs, six gained a resolved check. Four retained their withholding decisions. LeMaitre Vascular moved from ABSTAIN to PASS and Grand Canyon Education moved from REVIEW to PASS. Each of the four supporting inputs independently restores withholding if verification is withdrawn. No triggered rule changed. This is an exploratory paired comparison selected for prior acquisition success. It does not measure the error rate in either production arm.

## Sixteen unresolved endpoint cases

The [source file](updates.json) identifies the first subsequent quarterly report or a subsequent annual amendment, its digest, comparative evidence and the next unresolved question for each company. Later disclosures support retrospective investigation only. We retain all 16 original UNKNOWN endpoints and do not assign a growth rate to a zero base. In particular, 1509261, 1541157, 1781174 and 1912540 provided additional inception-to-date evidence. The product-only qualification for 1661059 still matters.

The following sensitivities use the two original balance-sheet columns and the unit allowances in [targeted.interval](targeted.py). Values are percentage points of change in debt to assets. The event boundary is +10 points.

| CIK | Conditional finding |
|---|---|
| 1546853 | Related accruals split into services and dividends (126,607 + 119,105 and 59,455 + 107,485). Excluding both still leaves −9.980 to +11.464. First-quarter operating inflow 157,268 less FX loss 4,607 equals net cash increase 152,661. A zero net residual cannot exclude offsetting gross purchases. |
| 1589150 | The subsequent comparative repeats total liabilities 6,555,811. Detail still sums to 6,555,809 after removing the duplicated notes subtotal. |
| 1716621 | The amendment confirms the royalty exchange. Excluding the royalty pair from principal gives +11.334 to +27.704. Including both current and long-term royalties gives −16.663 to −0.250. The two treatments imply opposite outcomes. |
| 1784058 | Classifying all related-party payments as financing while varying other current liabilities gives −562.472 to +552.247. The note combines advances and payments on behalf. |
| 1785056 | The comparative combines 4,842 of accruals and 7 of tax into 4,849 (USD thousands). The current total remains 31,285. This regrouping supplies no new principal. |
| 1852016 | 540,000 of the 1,358,942 related balance is administrative fees. Keep the residual separate from the 3,800,000 sponsor loan. |
| 1912540 | Counting both founder balances as financing gives −4,299.055 to −4,257.524. The very small asset denominators amplify changes. Revenue growth remains undefined. |

Run `python -m research.annual_panel.autonomous` for the offline checks. Add `--source DIR --reports REPORTS` to re-read the 16 subsequent filings as accession.htm, the 70 independent instances as accession.xml and the original extension reports as accession.json. The paired replay uses the already pinned inputs, verifies each changed decision certificate and checks verification withdrawal.
