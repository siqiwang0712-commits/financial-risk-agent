"""Consolidated funding, earnings and balance-sheet screens. No regulatory thresholds."""


def sector_inputs(meta, p):
    if p["name"] not in {"Banking", "Insurance"}:
        return [], {}, {}
    bank = p["name"] == "Banking"
    values = {}
    sources = {}
    rules = []
    facts = {}
    for f in meta.get("facts", []) + meta.get("sector_facts", []):
        if (
            f["verified"]
            and f["issuer"] == meta["cik"]
            and f["accession"] == meta["accession"]
            and f["unit"] == "USD"
            and f["filed"] <= meta["as_of"]
        ):
            facts[f["item"], f["end"]] = f
    current = meta.get("period")
    previous = (meta.get("previous") or {}).get("period")

    def screen(
        name, dimension, items, formula, threshold, description, severity="medium"
    ):
        keys = [
            (s.strip("-"), previous if s.startswith("-") else current)
            for s in items.split()
        ]
        rows = [facts[k] for k in keys if k in facts]
        sources[name] = [dict(v, quote=v["concept"], period=v["end"]) for v in rows]
        try:
            values[name] = (
                formula(*(v["amount"] for v in rows))
                if len(rows) == len(keys)
                else None
            )
        except ZeroDivisionError:
            values[name] = None
        rising = name in {
            "time_deposit_mix",
            "allowance_change",
            "reinsurance_change",
            "reserve_change",
            "claims_pressure",
        }
        if rising and values[name] is not None:
            values[name] = -values[name]
        rules.append(
            {
                "id": "FIN_" + name.upper(),
                "category": dimension,
                "severity": severity,
                "conditions": [
                    {
                        "metric": name,
                        "operator": ">" if rising else "<",
                        "value": -threshold if rising else threshold,
                    }
                ],
                "rationale": description,
                "inputs": items,
            }
        )

    def growth(a, b):
        return (a - b) / abs(b)

    screen(
        "book_capital_change",
        "solvency_leverage",
        "shareholder_equity -shareholder_equity",
        growth,
        -0.1,
        "Book equity fell by more than 10%. Check losses, distributions and valuation changes.",
        "high",
    )
    screen(
        "earnings_change",
        "profitability",
        "net_income -net_income",
        growth,
        -0.2,
        "Net income fell by more than 20% of prior earnings magnitude.",
    )
    screen(
        "asset_return",
        "profitability",
        "net_income total_assets",
        lambda a, b: a / b,
        0,
        "Net loss relative to closing assets.",
        "high",
    )
    if bank:
        screen(
            "deposit_change",
            "liquidity",
            "deposits -deposits",
            growth,
            -0.05,
            "Deposits declined over 5%. Review replacement funding and maturities.",
            "high",
        )
        screen(
            "spread_income_change",
            "profitability",
            "net_interest -net_interest",
            growth,
            -0.1,
            "Net interest income declined over 10%. Review asset and deposit repricing.",
        )
        screen(
            "deposit_cost_gap",
            "liquidity",
            "net_interest deposit_cost -net_interest -deposit_cost",
            lambda a, b, c, d: growth(a, c) - growth(b, d),
            -0.2,
            "Deposit expense growth outpaced net interest income growth by over 20 points.",
        )
        screen(
            "time_deposit_mix",
            "liquidity",
            "time_deposits deposits -time_deposits -deposits",
            lambda a, b, c, d: c / d - a / b,
            -0.05,
            "Time deposit share rose over five points. Check rollover costs.",
        )
        screen(
            "allowance_change",
            "earnings_quality",
            "loan_allowance loans_net -loan_allowance -loans_net",
            lambda a, b, c, d: c / (c + d) - a / (a + b),
            -0.005,
            "Allowance share rose over 50 basis points. Check loss experience and loan mix.",
        )
    else:
        screen(
            "premium_change",
            "business",
            "premiums -premiums",
            growth,
            -0.1,
            "Net earned premiums fell over 10%. Review renewals and changes in coverage.",
        )
        screen(
            "claims_pressure",
            "earnings_quality",
            "claims premiums -claims -premiums",
            lambda a, b, c, d: c / d - a / b,
            -0.05,
            "Benefits and claims rose over five points relative to premiums. Check product mix and reserve changes.",
        )
        screen(
            "investment_change",
            "profitability",
            "investment_income -investment_income",
            growth,
            -0.15,
            "Investment income fell over 15%. Check asset mix and reinvestment.",
        )
        screen(
            "reinsurance_change",
            "business",
            "ceded direct -ceded -direct",
            lambda a, b, c, d: c / d - a / b,
            -0.05,
            "Ceded premiums rose over five points relative to direct premiums. Review reinsurance terms.",
        )
        screen(
            "reserve_change",
            "earnings_quality",
            "claim_reserves premiums -claim_reserves -premiums",
            lambda a, b, c, d: c / d - a / b,
            -0.15,
            "Unpaid claims relative to annual premiums rose over 15 points. Check reserve development.",
        )
    p["sector_metrics"] = values
    p["sector_balances"] = {
        k: f["amount"] for (k, t), f in facts.items() if t == current
    }
    p["benchmark"] = (
        "Consolidated financial screen only. Regulatory capital, reserve sufficiency and peer ranks are outside this score."
    )
    return rules, values, sources
