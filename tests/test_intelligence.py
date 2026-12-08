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
    assert next(c for c in checks if c["id"] == "LIQ_007")["status"] == "MISSING"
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
