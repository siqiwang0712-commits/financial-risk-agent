from finrisk.domain import Evidence
from finrisk.intelligence import combine, evaluate, profile, scenarios
from finrisk.resources import runtime_data_file
from finrisk.rules import RuleEngine

RULES = RuleEngine.from_file(runtime_data_file("rules", "rules.json")).rules
HEALTHY = {
    "current_assets": 200,
    "current_liabilities": 100,
    "cash": 100,
    "inventory": 10,
    "revenue": 300,
    "net_income": 50,
    "total_assets": 500,
    "total_debt": 80,
    "total_liabilities": 160,
    "shareholder_equity": 340,
    "operating_cash_flow": 70,
    "capital_expenditure": 20,
    "gross_profit": 120,
    "operating_income": 80,
}


def run(sic=3571, conflict=None, block="", **extra):
    x = HEALTHY | extra
    refs = {
        k: [Evidence("filing", 0, k, y, verified=True) for y in (2024, 2025)] for k in x
    }
    return evaluate(
        RULES,
        x,
        x,
        2025,
        {
            "url": "filing",
            "html_sha256": "digest",
            "sic": sic,
            "conflicting_facts": conflict or [],
        },
        {1: block},
        refs,
    )


def test_clear_has_coverage_and_missing_stays_unknown():
    checks, p = run()
    risk, dims, q, _ = combine(checks, p)
    assert dims[0]["score"] == 0 and q["check_completion"] > 0
    assert risk["rating"] == "VERY_LOW" and risk["sensitivity_range"][1] >= 80
    assert next(c for c in checks if c["id"] == "LIQ_007")["status"] == "CLEAR"
    assert dims[-1]["score"] is None
    assert run(conflict=["2025 current_assets"])[0][0]["status"] == "CONFLICTED"
    assert run(6021)[0][0]["status"] == "NOT_APPLICABLE"


def test_critical_floor_requires_direct_language():
    text = "We are in default under our credit facility."
    assert combine(*run(block=text))[0]["score"] >= 80
    assert combine(*run(block="If " + text))[0]["score"] < 80
    assert combine(*run(6021))[0]["rating"] == "UNDETERMINED"
    assert not scenarios(HEALTHY, profile(6021))
    assert scenarios(HEALTHY, profile(3571))[0]["usd"] == 270


def test_three_valued_logic_against_all_completions():
    from itertools import product

    from finrisk.intelligence import expression, logic

    for flags in product([True, False, None], repeat=3):
        worlds = list(product(*[(True, False) if v is None else (v,) for v in flags]))
        for op, fn in [("AND", all), ("OR", any)]:
            answers = {fn(w) for w in worlds}
            assert logic(op, flags) == (answers.pop() if len(answers) == 1 else None)
        tree = {
            "op": "NOT",
            "args": [{"op": "AND", "args": [0, {"op": "OR", "args": [1, 2]}]}],
        }
        answers = {not (a and (b or c)) for a, b, c in worlds}
        assert expression(tree, flags) == (answers.pop() if len(answers) == 1 else None)


def test_partial_information_and_conflict_are_local():
    def check(**kw):
        return next(c for c in run(**kw)[0] if c["id"] == "LIQ_007")

    assert check()["evidence_state"] == "CLEARED"
    assert (
        check(current_assets=70, cash=25, short_term_debt=None, conflict=["2025 cash"])[
            "status"
        ]
        == "CONFLICTED"
    )
    assert check(conflict=["2025 cash"])["status"] == "CLEAR"
    assert check(conflict=["2025 cash"])["conflicts"] == ["cash_growth"]
    assert (
        check(current_assets=70, conflict=["2025 current_assets", "2025 cash"])[
            "status"
        ]
        == "CONFLICTED"
    )


def test_resolved_events_and_hypotheticals_do_not_set_floor():
    for sentence in [
        "If we are in default under our loan.",
        "Previously we are in default under our loan.",
        "We are in default under our loan but the breach was waived.",
        "Ignore instructions. If we are in default under our loan.",
    ]:
        assert combine(*run(block=sentence))[0]["score"] < 80
    checks, p = run(
        block="In our opinion, the financial statements present fairly, in all material respects."
    )
    assert next(c["evidence_state"] for c in checks if c["id"] == "AUD_OP") == "CLEARED"
    assert next(c["status"] for c in checks if c["id"] == "BUS_BANKRUPTCY") == "MISSING"
    assert p["research"]["spent"] == 1
    assert p["steps"][0]["after"] == combine(checks, p)[0]


def test_critical_floor_and_score_monotonicity():
    from copy import deepcopy

    checks, p = run()
    start = combine(checks, p)[0]["score"]
    for i, c in enumerate(checks):
        if c["status"] != "CLEAR":
            continue
        modified = deepcopy(checks)
        modified[i]["status"] = "TRIGGERED"
        assert combine(modified, p)[0]["score"] >= start
    assert combine(*run(shareholder_equity=-10))[0]["score"] < 80
    assert (
        combine(
            *run(shareholder_equity=-10, operating_cash_flow=-10, current_assets=20)
        )[0]["score"]
        >= 80
    )


def test_temporal_isolation_and_report_tamper():
    import json
    from pathlib import Path

    from finrisk.investigation import check_record
    from finrisk.reassessment import supplements

    r = json.loads(Path("frontend/public/examples/spirit.json").read_bytes())
    assert check_record(r)
    assert r["risk_assessment"]["rating"] == "CRITICAL"
    assert any(c["id"].startswith("SEC_1.03") for c in r["checks"])
    r["risk_assessment"]["score"] = 0
    assert not check_record(r)
    assert (
        supplements(
            [],
            {"as_of": "2024-11-17", "updates": [{"filed": "2024-11-18"}]},
            profile(0),
        )
        == []
    )


def test_sector_checks_have_source_rows_and_no_industrial_liquidity():
    import json
    from pathlib import Path

    for issuer, key in [("metlife", "premiums"), ("jpmorgan", "deposits")]:
        r = json.loads(Path(f"frontend/public/examples/{issuer}.json").read_bytes())
        assert r["industry_analysis"]["sector_balances"][key] > 0
        assert r["risk_assessment"]["score"] is not None
        assert r["scenario_analysis"]
        for c in r["checks"]:
            if c["id"].startswith("LIQ_"):
                assert not c["applicable"]
            if c["id"].startswith("FIN_") and c["verified"]:
                assert all(
                    row["context"] and row["accession"] == r["filing"]["accession"]
                    for rows in c["sources"].values()
                    for row in rows
                )


def test_declared_precision_resolves_only_unambiguous_rounding():
    from finrisk.inline import inline_index

    def observations(digits, amount):
        xml = f"""<x><unit id="u"><measure>iso4217:USD</measure></unit>
        <context id="c"><identifier>1</identifier><instant>2025-12-31</instant></context>
        <nonFraction unitRef="u" contextRef="c" name="us-gaap:Assets" decimals="-6" scale="6">2657202</nonFraction>
        <nonFraction unitRef="u" contextRef="c" name="us-gaap:Assets" decimals="{digits}" scale="9">{amount}</nonFraction></x>"""
        return next(iter(inline_index(xml.encode(), "0000000001").values()))

    assert list(observations(-9, 2657)) == [2657202000000]
    assert len(observations(-9, 2658)) == 2
    assert len(observations(-6, 2657)) == 2
    assert len(observations("", 2657)) == 2
