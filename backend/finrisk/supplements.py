"""Accession-bound exhibits and post-annual signals. Quarterly flows stay separate."""

import hashlib
import re
from datetime import date

from .inline import inline_index
from .xbrl import SEC_ARCHIVES

SECTOR_TAGS = {
    "deposits": "Deposits",
    "time_deposits": "TimeDeposits",
    "deposit_cost": "InterestExpenseDeposits",
    "net_interest": "InterestIncomeExpenseNet",
    "loan_allowance": "FinancingReceivableAllowanceForCreditLossExcludingAccruedInterest",
    "loans_net": "FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss",
    "premiums": "PremiumsEarnedNet",
    "claims": "PolicyholderBenefitsAndClaimsIncurredNet",
    "investment_income": "NetInvestmentIncome",
    "claim_reserves": "LiabilityForClaimsAndClaimsAdjustmentExpense",
    "ceded": "CededPremiumsEarned",
    "direct": "DirectPremiumsEarned",
    "group_equity": "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "group_profit": "ProfitLoss",
}
FLOWS = {
    "deposit_cost",
    "net_interest",
    "premiums",
    "claims",
    "investment_income",
    "ceded",
    "direct",
    "group_profit",
}


def exhibit(client, filing, cik, primary):
    base = filing["url"].rsplit("/", 1)[0]
    listing = client.get_bytes(base + "/" + filing["accession"] + "-index.html").decode(
        "utf8", "replace"
    )
    prefix = base.removeprefix("https://www.sec.gov") + "/"
    names = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", listing, re.IGNORECASE | re.DOTALL):
        if re.search(r">\s*EX-13(?:\.\d+)?\s*</td>", row, re.IGNORECASE):
            names += re.findall(
                r'href="/ix\?doc='
                + re.escape(prefix)
                + r'([a-zA-Z0-9][a-zA-Z0-9_.-]{0,240}\.html?)"',
                row,
            )
    if len(names) != 1:
        return None
    url = base + "/" + names[0]
    raw = client.get_bytes(url)
    ix = inline_index(raw, cik, resources=primary)
    if not any(k == "us-gaap:Assets" and e == filing["period"] for k, u, s, e in ix):
        return None
    return ix, url, raw


def extract_sector(index, period, filing, cik, url):
    tags = {"us-gaap:" + v: k for k, v in SECTOR_TAGS.items()}
    out = {}
    for (concept, unit, start, end), matches in index.items():
        item = tags.get(concept)
        if not item or end != period or unit != "USD" or len(matches) != 1:
            continue
        if item in FLOWS:
            if (
                not start
                or not 350
                <= (date.fromisoformat(end) - date.fromisoformat(start)).days
                <= 378
            ):
                continue
        elif start:
            continue
        amount, context = next(iter(matches.items()))
        key = (item, end)
        fact = {
            "issuer": cik,
            "filed": filing["filed"],
            "verified": True,
            "currency": "USD",
            "amended": filing["form"].endswith("/A"),
            "item": item,
            "amount": float(amount),
            "concept": concept,
            "context": context,
            "start": start,
            "end": end,
            "unit": unit,
            "accession": filing["accession"],
            "url": url,
        }
        out[key] = fact if key not in out else None
    return [v for v in out.values() if v]


def updates(client, recent, cik, filing, cutoff, parser_type):
    candidates = []
    for i, form in enumerate(recent["form"]):
        if form not in ("10-Q", "10-Q/A", "8-K", "8-K/A"):
            continue
        filed = recent["filingDate"][i]
        end = recent["reportDate"][i]
        doc = recent["primaryDocument"][i]
        acc = recent["accessionNumber"][i]
        if not (
            filing["filed"] < filed <= cutoff
            and end
            and end <= filed
            and re.fullmatch(r"\d{10}-\d{2}-\d{6}", acc)
            and re.fullmatch(r"[\w][\w.-]{0,240}\.html?", doc, re.ASCII)
        ):
            continue
        items = (
            sorted(
                set(recent["items"][i].replace(" ", "").split(","))
                & {"1.03", "2.04", "4.02"}
            )
            if "items" in recent
            else []
        )
        if form.startswith("8") and not items:
            continue
        if form.startswith("10") and end <= filing["period"]:
            continue
        candidates.append(
            {
                "form": form,
                "filed": filed,
                "period": end,
                "accession": acc,
                "items": items,
                "url": f"{SEC_ARCHIVES}/{int(cik)}/{acc.replace('-', '')}/{doc}",
            }
        )
    candidates.sort(key=lambda d: (d["filed"], d["accession"]), reverse=True)
    events = [c for c in candidates if c["items"]][:4]
    quarter = next((c for c in candidates if not c["items"]), None)
    if quarter:
        events.append(quarter)
        try:
            data = client.get_bytes(quarter["url"])
            ix = inline_index(data, cik)
            quarter["sha256"] = hashlib.sha256(data).hexdigest()
            if ix and re.search(
                rb"substantial|material weakness|in default|chapter 11", data, re.IGNORECASE
            ):
                parser = parser_type()
                parser.feed(data.decode("utf-8", "replace"))
                text = " ".join(" ".join(parser.parts).split())
                quarter["passages"] = [
                    {
                        "offset": m.start(),
                        "text": text[max(0, m.start() - 350) : m.end() + 300],
                    }
                    for m in re.finditer(
                        r"substantial doubt|in default under|identified a material weakness|relief under chapter",
                        text,
                        re.IGNORECASE,
                    )
                ][:12]
            quarter["balances"] = {}
            for tag in [
                "Assets",
                "Liabilities",
                "AssetsCurrent",
                "LiabilitiesCurrent",
                "CashAndCashEquivalentsAtCarryingValue",
                "Deposits",
            ]:
                rows = ix.get(("us-gaap:" + tag, "USD", None, quarter["period"]), {})
                if len(rows) == 1:
                    val, ctx = next(iter(rows.items()))
                    quarter["balances"][tag] = {
                        "amount": float(val),
                        "context": ctx,
                        "unit": "USD",
                    }
        except (OSError, ValueError, RuntimeError):
            quarter["unavailable"] = True
    return events
