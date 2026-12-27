"""Optional second filing for the review queue. Never supply a financial input."""

import hashlib
import re
from datetime import date
from decimal import Decimal

from .acquire import FilingText
from .xbrl import SEC_ARCHIVES

VERSION = "earnings-exhibit/v1"
# Only unambiguous annual two-column consolidated USD-style cash flow tables.
NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
AMOUNTS = re.compile(
    rf"Net cash provided by operating activities \$? *({NUMBER}) \$? *{NUMBER} "
    rf"Investing activities: Capital expenditures \( *({NUMBER}) *\) \( *{NUMBER} *\)",
    re.IGNORECASE,
)


def read_statement(raw, period):
    if len(raw) > 5_000_000:
        return None
    parser = FilingText()
    parser.feed(raw.decode("utf-8"))
    if parser.size >= 1500000:
        return None
    text = " ".join(" ".join(parser.parts).split())
    if not re.match(r"EX-99\.1\s", text, re.IGNORECASE):
        return None
    when = date.fromisoformat(period)
    end = f"{when.strftime('%B')} {when.day}, {when.year} {when.year - 1}"
    headers = list(
        re.finditer(
            r"Consolidated Statements? of Cash Flows (?:\(unaudited\) )?Year[s]? ended "
            + re.escape(end)
            + r" \(in (millions|thousands)\) Operating activities: Net income \$ ",
            text,
            re.IGNORECASE,
        )
    )
    if len(headers) != 1:
        return None
    header = headers[0]
    rows = list(AMOUNTS.finditer(text, header.end(), header.end() + 3500))
    if len(rows) != 1 or re.search(
        "quarter|months ended|consolidated statement",
        text[header.end() : rows[0].start()],
        re.IGNORECASE,
    ):
        return None
    scale = 1000000 if header[1].lower() == "millions" else 1000
    return {
        k: Decimal(v.replace(",", "")) * scale
        for k, v in zip(
            ("operating_cash_flow", "capital_expenditure"),
            rows[0].groups(),
            strict=True,
        )
    }


def check(client, p):
    """Read the unique original 8-K Item 2.02 and exhibit 99.1, never a later period."""
    cik, period = p["cik"], p["period"]
    end = date.fromisoformat(period)
    data = client.submissions(cik)
    if client._normalize_cik(data["cik"]) != cik:
        raise ValueError("Wrong issuer")
    recent = data["filings"]["recent"]
    filed = date.fromisoformat(
        recent["filingDate"][recent["accessionNumber"].index(p["accession"])]
    )
    releases = []
    for i, form in enumerate(recent["form"]):
        if form not in ("8-K", "8-K/A") or "2.02" not in recent["items"][i].split(","):
            continue
        received = date.fromisoformat(recent["filingDate"][i])
        if end < received <= filed and (received - end).days <= 95:
            releases.append((form, recent["accessionNumber"][i]))
    if len(releases) != 1 or releases[0][0] != "8-K":
        return {"status": "NO_UNIQUE_RELEASE"}
    acc = releases[0][1]
    if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", acc) or acc == p["accession"]:
        raise ValueError("Invalid earnings filing")
    base = f"{SEC_ARCHIVES}/{int(cik)}/{acc.replace('-', '')}/"
    index = client.get_json(base + "index.json")["directory"]["item"]
    names = [
        r["name"]
        for r in index
        if re.fullmatch(
            r"[a-z0-9_.-]*(?:exhibit|ex)?99[-_.]?0?1(?:[a-z_-][a-z0-9_.-]*)?\.html?",
            r["name"],
            re.IGNORECASE,
        )
    ]
    if len(names) != 1:
        return {"status": "NO_UNIQUE_EXHIBIT", "accession": acc}
    url = base + names[0]
    raw = client.get_bytes(url)
    receipt = {
        "accession": acc,
        "url": url,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "status": "INCOMPLETE",
    }
    amounts = read_statement(raw, period)
    if amounts:
        facts = {
            k: [Decimal(str(f["amount"])) for f in p["facts"] if f["item"] == k]
            for k in amounts
        }
        if all(len(values) == 1 for values in facts.values()):
            receipt.update(
                status="MATCH"
                if all(facts[k] == [v] for k, v in amounts.items())
                else "DIFFERENCE",
                amounts={k: str(v) for k, v in amounts.items()},
            )
    return receipt
