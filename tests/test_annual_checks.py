"""Independent arithmetic, evidence and delivery checks for the annual interface."""

import csv
import io
import json
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

import pytest
from finrisk.acquire import annual
from finrisk.inline import reconcile
from finrisk.metrics import calculate_metrics
from finrisk.online import analyze
from finrisk.screening import annual_checks, evaluate_checks
from finrisk.xbrl import SecClient

from scripts.check_annual_screens import replay
from scripts.verify_online import verify


def check(values, metric):
    return next(row for row in evaluate_checks(values) if row["metric"] == metric)


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("current_assets", 75, "open"),
        ("current_assets", 74, "alert"),
        ("operating_cash_flow", 0, "open"),
        ("operating_cash_flow", -1, "alert"),
        ("term_debt", 50, "open"),
        ("term_debt", 51, "alert"),
    ],
)
def test_strict_bounds_never_invent_point_values(field, value, expected):
    v = {field: value, "total_assets": 100, "current_liabilities": 100}
    metric = {
        "current_assets": "quick_ratio",
        "operating_cash_flow": "free_cash_flow",
        "term_debt": "debt_to_assets",
    }[field]
    q = check(v, metric)
    assert q["status"] == expected
    assert (q["value"] is None) == (expected == "open")
    assert calculate_metrics(v, 2024)[metric].value is None
    if expected == "open":
        assert q["crossing_usd"] == 0
    if expected == "alert":
        for x in [0, 1, 10, 1e6]:
            full = dict(v, inventory=x, capital_expenditure=-x, total_debt=value + x)
            assert check(full, metric)["status"] == "alert"


def test_undefined_fractions_do_not_clear():
    for n in (-10, 0):
        v = {
            "current_assets": 100,
            "current_liabilities": n,
            "net_income": n,
            "operating_cash_flow": 2,
        }
        assert check(v, "current_ratio")["status"] == "open"
        assert check(v, "cfo_to_net_income")["status"] == "open"


@pytest.mark.parametrize(
    "coarse, decimals",
    [
        (6700, "-6"),
        (6700, None),
        (6800, "-8"),
        (6743, "-8"),
    ],
)
def test_equal_precision_incompatible_or_ambiguous_duplicates_stay_open(
    coarse, decimals
):
    rows = [
        (Decimal(6693_000_000), "a", "-6"),
        (Decimal(coarse * 10**6), "b", decimals),
    ]
    assert reconcile(rows, {rows[0][0]}) is None
    assert reconcile(rows[:1], {rows[0][0], Decimal(1)}) is None


class Filing(SecClient):
    """Minimal reconstruction of Microsoft FY2024 debt, not a captured live response."""

    accession = "0000950170-25-100235"
    facts: ClassVar = {
        "LongTermDebt": 44937,
        "LongTermDebtCurrent": 2249,
        "LongTermDebtNoncurrent": 42688,
        "Assets": 512163,
        "CommercialPaper": 6693,
    }
    coarse = 6700

    def submissions(self, cik):
        return {
            "cik": cik,
            "name": "Reconstruction",
            "filings": {
                "recent": {
                    "form": ["10-K"],
                    "reportDate": ["2024-06-30"],
                    "filingDate": ["2025-07-30"],
                    "accessionNumber": [self.accession],
                    "primaryDocument": ["report.htm"],
                }
            },
        }

    def companyfacts(self, cik):
        def row(value):
            return {
                "val": value * 10**6,
                "fy": 2024,
                "fp": "FY",
                "form": "10-K",
                "end": "2024-06-30",
                "filed": "2025-07-30",
                "accn": self.accession,
            }

        data = {k: {"units": {"USD": [row(v)]}} for k, v in self.facts.items()}
        data["CommercialPaper"]["units"]["USD"].append(row(self.coarse))
        return {"cik": cik, "facts": {"us-gaap": data}}

    def get_bytes(self, url):
        def item(tag, value, decimals):
            return f'<nonFraction unitRef="u" contextRef="c" name="us-gaap:{tag}" scale="6" decimals="{decimals}">{value}</nonFraction>'

        return (
            '<html><unit id="u"><measure>iso4217:USD</measure></unit>'
            '<context id="c"><identifier>789019</identifier><instant>2024-06-30</instant></context>'
            + "".join(item(k, v, -6) for k, v in self.facts.items())
            + item("CommercialPaper", self.coarse, -8)
            + "</html>"
        ).encode()


def test_msft_debt_rounding_is_order_independent_and_auditable():
    client = Filing("FinRisk checks@example.org")
    r = analyze(client, "789019")
    assert r["inputs"]["current"]["total_debt"] == 51630e6
    assert r["filing"]["reconciled"][0]["amount"] == 6693e6
    assert r["assessment"]["metrics"]["debt_to_assets"]["value"] == pytest.approx(
        51630 / 512163
    )
    assert not r["filing"]["conflicting_facts"]
    assert reconcile(
        [(Decimal("6700e6"), "b", "-8"), (Decimal("6693e6"), "a", "-6")],
        {Decimal("6693e6")},
    ) == (Decimal("6693e6"), "a")
    client.coarse = 6900
    _, _, current, _, _, filing, _ = annual(client, "789019")
    assert "2024 commercial_paper" in filing["conflicting_facts"]
    assert "total_debt" not in current and "short_term_debt" not in current
    assert check(current, "debt_to_assets")["status"] == "open"


@pytest.mark.parametrize("slug", ["apple", "home-depot"])
def test_saved_screen_replay_and_export_agreement(slug):
    path = Path("frontend/public/examples") / slug
    r = json.loads(path.with_suffix(".json").read_bytes())
    c = json.loads(path.with_suffix(".certificate.json").read_bytes())
    assert verify(r, c)
    rows = {
        row["metric"]: row
        for row in csv.DictReader(io.StringIO(path.with_suffix(".csv").read_text()))
    }
    for q in r["brief"]["checks"]:
        row = rows[q["metric"]]
        assert row["check_rule"] == q["rule"] and row["check_status"] == q["status"]
        if q["basis"] == "exact":
            assert float(row["check_value"]) == float(row["value"]) == q["value"]
    r["brief"]["checks"][0]["status"] = "clear"
    with pytest.raises(ValueError, match="Annual checks"):
        verify(r, c)


@pytest.mark.parametrize(
    "change",
    [
        {"verified": False},
        {"unit": "EUR"},
        {"document": "other"},
        {"period": "2000-01-01"},
        {"value": 0},
    ],
)
def test_wrong_evidence_only_withholds_affected_questions(change):
    r = json.loads(Path("frontend/public/examples/apple.json").read_bytes())
    inputs = r["inputs"]
    for e in inputs["source_map"]["current_assets"]:
        e.update(change)
    result = annual_checks(inputs, r["filing"]["period"])
    assert [q["status"] for q in result] == [
        "open",
        "open",
        "clear",
        "clear",
        "clear",
        "clear",
    ]


def test_masked_development_replay():
    result = replay()
    assert result["records"] == 2000
    availability = result["availability"]
    assert availability["exact"] == 7280 and availability["exact_errors"] == 0
    assert availability["upper"] == 542
    assert sum(s["conditional"] for s in result["masked"].values()) == 1852
    assert sum(s["answered"] for s in result["masked"].values()) == 671
    assert all(
        s["errors"] == s["conditional_errors"] == 0 for s in result["masked"].values()
    )


class Revenue(SecClient):
    unavailable = False

    def submissions(self, cik):
        recent = {
            "form": ["10-K"] * 2,
            "reportDate": ["2025-12-31", "2024-12-31"],
            "filingDate": ["2026-02-01", "2025-02-01"],
            "accessionNumber": ["0000000001-26-000001", "0000000001-25-000001"],
            "primaryDocument": ["2025.htm", "2024.htm"],
        }
        return {"name": "Revenue fixture", "cik": cik, "filings": {"recent": recent}}

    def companyfacts(self, cik):
        recent = self.submissions(cik)["filings"]["recent"]
        rows = [
            {
                "fy": y,
                "fp": "FY",
                "form": "10-K",
                "accn": recent["accessionNumber"][i],
                "filed": recent["filingDate"][i],
                "start": f"{y}-01-01",
                "end": recent["reportDate"][i],
                "val": amount,
            }
            for i, (y, amount) in enumerate(((2025, 70), (2024, 100)))
        ]
        return {
            "cik": cik,
            "facts": {"us-gaap": {"Revenues": {"units": {"USD": rows}}}},
        }

    def get_bytes(self, url):
        current = url.endswith("2025.htm")
        if self.unavailable and not current:
            raise OSError
        year, amount = (2025, 70) if current else (2024, 100)
        return (
            '<html><unit id="u"><measure>iso4217:USD</measure></unit>'
            '<context id="c"><identifier>1</identifier>'
            f"<startDate>{year}-01-01</startDate><endDate>{year}-12-31</endDate></context>"
            f'<nonFraction contextRef="c" name="us-gaap:Revenues" unitRef="u">{amount}</nonFraction></html>'
        ).encode()


def test_prior_filing_must_supply_its_own_proof():
    client = Revenue("FinRisk checks@example.org")
    matched = analyze(client, "1")
    client.unavailable = True
    located = analyze(client, "1")
    for r in (matched, located):
        assert r["assessment"]["metrics"]["revenue_growth"]["value"] == -0.3
        assert "PRO_005" in [
            rule["rule_id"] for rule in r["assessment"]["triggered_rules"]
        ]
    assert matched["filing"]["previous"]["html_sha256"]
    assert matched["filing"]["snapshot"] != located["filing"]["snapshot"]
    assert matched["assessment"]["final_decision"] == "REVIEW"
    assert located["assessment"]["final_decision"] == "ABSTAIN"


def test_contradicted_term_balance_cannot_support_a_lower_bound():
    client = Filing("FinRisk checks@example.org")
    client.facts = dict(client.facts, LongTermDebt=300000)
    r = analyze(client, "789019")
    assert "2024 total_debt" in r["filing"]["conflicting_facts"]
    assert (
        next(row for row in r["brief"]["checks"] if row["rule"] == "SOL_002")["status"]
        == "open"
    )


@pytest.mark.parametrize(
    "metric,field,limit",
    [
        ("quick_ratio", "inventory", 25),
        ("free_cash_flow", "capital_expenditure", 15),
        ("debt_to_assets", "short_term_debt", 30),
    ],
)
def test_counterfactual_stays_open_until_input_is_supplied(metric, field, limit):
    values = {
        "current_assets": 100,
        "current_liabilities": 100,
        "operating_cash_flow": 15,
        "total_assets": 100,
        "term_debt": 20,
    }
    q = check(values, metric)
    assert q["if_above"] == field and q["crossing_usd"] == limit
    assert q["status"] == "open" and q["value"] is None
    for x in (limit - 1, limit, limit + 1):
        full = dict(values, inventory=x, capital_expenditure=-x, total_debt=20 + x)
        assert (check(full, metric)["status"] == "alert") == (x > limit)
