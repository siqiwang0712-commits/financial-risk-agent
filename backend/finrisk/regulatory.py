"""Descriptive FR Y-9C capital ratios for the same consolidated holding company."""

from .industry import distribution, packed
from .screening import verified_amounts

REG_HASH = "893ba5d59b53d479ec21d9e1bb87643d7699f37fdf9e2e422bf68f1c40b97322"


def regulatory(inputs, context):
    if (
        inputs["entity_type"] != "bank"
        or not context["html_sha256"]
        or context["conflicting_facts"]
    ):
        return None
    data = packed("regulatory", REG_HASH)
    period = context["period"].replace("-", "")
    table = data.get(period)
    if not table:
        return None
    match = table["issuers"].get(str(context["cik"]).zfill(10))
    if not match or match[1] != context["accession"]:
        return None
    rssd = match[0]
    rows = table["rows"]
    current = next(r for r in rows if r[0] == rssd)
    assets = verified_amounts(inputs, context["period"]).get("total_assets")
    if not assets or abs(current[1] - assets) > 500_000:
        return None
    prior = data.get(str(int(period) - 10000), {})
    previous = next((r for r in prior.get("rows", []) if r[0] == rssd), None)
    return {
        "scope": "HOLDING_COMPANY_SNAPSHOT",
        "period": context["period"],
        "rssd": rssd,
        "assets_usd": current[1],
        "artifact": REG_HASH,
        "source_sha256": table["sha256"],
        "prior_sha256": prior.get("sha256") if previous else None,
        "source": "https://www.ffiec.gov/npw/FinancialReport/ReturnBHCFZipFiles?zipfilename=BHCF"
        + period
        + ".ZIP",
        "metrics": {
            code: {
                "value": current[i],
                "prior": previous[i] if previous else None,
                **distribution([r[i] for r in rows if r[0] != rssd], current[i]),
            }
            for i, code in enumerate(table["codes"], 2)
        },
    }
