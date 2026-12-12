"""Cross-path regression checks using public SEC facts and synthetic documents."""

import json
from pathlib import Path

import pymupdf
import pytest
from finrisk.acquire import annual
from finrisk.domain import Evidence, NarrativeClaim
from finrisk.evidence import EvidenceVerifier, claim_is_grounded
from finrisk.llm import MockNarrativeProvider
from finrisk.metrics import calculate_metrics
from finrisk.online import excerpts
from finrisk.pipeline import FinRiskPipeline
from finrisk.tools.ingestion import ingest_pdf
from finrisk.xbrl import SecClient, parse_companyfacts, values_by_year

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("slug", "millions"), [("apple", 80111), ("home-depot", 53861)]
)
def test_same_debt_across_sec_entry_points(monkeypatch, slug, millions):
    sample = json.loads(
        (ROOT / "frontend/public/examples" / f"{slug}.json").read_text()
    )
    filing = sample["filing"]
    year = int(filing["period"][:4])
    concepts = {}
    for fact in filing["facts"]:
        if fact["end"] != filing["period"]:
            continue
        row = {
            "fy": year,
            "fp": "FY",
            "form": filing["form"],
            "filed": filing["filed"],
            "accn": fact["accession"],
            "end": fact["end"],
            "val": fact["amount"],
        }
        if fact["start"]:
            row["start"] = fact["start"]
        concepts[fact["concept"].split(":")[-1]] = {"units": {fact["unit"]: [row]}}
    payload = {"cik": filing["cik"], "facts": {"us-gaap": concepts}}
    recent = {
        "form": [filing["form"]],
        "filingDate": [filing["filed"]],
        "reportDate": [filing["period"]],
        "accessionNumber": [filing["accession"]],
        "primaryDocument": [filing["url"].split("/")[-1]],
    }
    client = SecClient("test review@example.org")
    monkeypatch.setattr(
        client,
        "submissions",
        lambda cik: {"name": slug, "cik": cik, "filings": {"recent": recent}},
    )
    monkeypatch.setattr(client, "companyfacts", lambda cik: payload)
    monkeypatch.setattr(client, "get_bytes", lambda url: b"")
    _, _, current, _, refs, _, _ = annual(client, filing["cik"])
    normalized = values_by_year(parse_companyfacts(payload))[year]
    assert current["total_debt"] == normalized["total_debt"] == millions * 1e6
    assert sum(e.value for e in refs["total_debt"]) == current["total_debt"]
    assert normalized["short_term_debt"] == current["commercial_paper"]
    review = FinRiskPipeline(ROOT).assess(slug, year, normalized)
    assert (
        review.metrics["debt_to_assets"].value
        == sample["assessment"]["metrics"]["debt_to_assets"]["value"]
    )
    assert ("SOL_002" in {r.rule_id for r in review.triggered_rules}) == (
        slug == "home-depot"
    )


def synthetic_facts(**values):
    row = {
        "fy": 2025,
        "fp": "FY",
        "end": "2025-12-31",
        "filed": "2026-02-04",
        "accn": "1",
        "form": "10-K",
    }
    concepts = {k: {"units": {"USD": [dict(row, val=v)]}} for k, v in values.items()}
    return {"synthetic": True, "facts": {"us-gaap": concepts}}


def test_borrowings_include_paper_and_restricted_cash_is_not_liquid():
    payload = synthetic_facts(
        ShortTermBorrowings=20,
        CommercialPaper=8,
        LongTermDebtCurrent=10,
        LongTermDebtNoncurrent=70,
        LiabilitiesCurrent=100,
        CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents=95,
    )
    values = values_by_year(parse_companyfacts(payload))[2025]
    assert values["total_debt"] == 100
    assert values["cash_including_restricted"] == 95
    metrics = calculate_metrics(values, 2025)
    assert metrics["net_debt"].value is None and metrics["cash_ratio"].value is None
    payload["facts"]["us-gaap"].update(
        synthetic_facts(CashAndCashEquivalentsAtCarryingValue=10)["facts"]["us-gaap"]
    )
    values = values_by_year(parse_companyfacts(payload))[2025]
    assert calculate_metrics(values, 2025)["cash_ratio"].value == 0.1


@pytest.mark.parametrize("dimension", ["accession", "period", "unit", "missing"])
def test_no_partial_or_mixed_debt_even_after_metric_fallback(dimension):
    payload = synthetic_facts(
        ShortTermBorrowings=5,
        LongTermDebtCurrent=10,
        LongTermDebtNoncurrent=70,
        Assets=100,
    )
    units = payload["facts"]["us-gaap"]["LongTermDebtCurrent"]["units"]
    if dimension == "period":
        units["USD"][0]["end"] = "2025-09-30"
    elif dimension == "accession":
        units["USD"][0]["accn"] = "2"
    elif dimension == "unit":
        units["EUR"] = units.pop("USD")
    else:
        units.clear()
    values = values_by_year(parse_companyfacts(payload))[2025]
    assert "total_debt" not in values
    assert calculate_metrics(values, 2025)["debt_to_assets"].value is None


@pytest.mark.parametrize(
    ("last", "prior"), [("N/A", None), ("-", None), ("–", None), ("0", 0), ("185", 185)]
)
def test_note_column_survives_missing_pdf_cells(tmp_path, last, prior):
    source = tmp_path / "synthetic.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text(
            (72, 72),
            (
                "CONSOLIDATED BALANCE SHEET\nAmounts in millions USD\n"
                "                         Note    2025     2024\n"
                f"Total current assets      7       200      {last}\n"
                "Total current liabilities 8       150      140\n"
                "Cash and cash equivalents 9        20       25"
            ),
            fontname="china-s",
            fontsize=8,
            encoding=pymupdf.TEXT_ENCODING_LATIN,
        )
        pdf.save(source)
    result = ingest_pdf(source, "annual", 2025)
    assert calculate_metrics(result["current"], 2025)[
        "current_ratio"
    ].value == pytest.approx(4 / 3)
    assert result["previous"].get("current_assets") == (
        None if prior is None else prior * 1e6
    )
    assert result["extraction"]["review_required"] is (prior is None)


def test_ambiguous_row_is_withheld_and_year_like_amounts_are_not_headers(tmp_path):
    source = tmp_path / "synthetic.txt"
    source.write_text(
        "BALANCE SHEET\nNote 2025 2024\nTotal current assets 7 200\n"
        "Total assets 8 2020 2019\nCash and cash equivalents 9 — 25"
    )
    result = ingest_pdf(source, "annual", 2025)
    assert result["current"] == {"total_assets": 2020}
    assert result["previous"]["cash"] == 25
    assert "current_assets" not in result["source_map"]
    assert result["extraction"]["review_required"]


def test_period_specific_provenance_for_levels_growth_and_partial_averages():
    current = {
        "total_assets": 100,
        "inventory": 20,
        "revenue": 100,
        "gross_profit": 50,
        "operating_cash_flow": 25,
        "capital_expenditure": 5,
        "net_income": 10,
    }
    previous = {
        "total_assets": 80,
        "revenue": 95,
        "operating_cash_flow": 15,
        "capital_expenditure": 5,
    }
    refs = {
        k: [
            Evidence("annual", 1, k, y)
            for y, data in [(2025, current), (2024, previous)]
            if k in data
        ]
        for k in current
    }
    a = FinRiskPipeline(ROOT).assess(
        "synthetic", 2025, current, previous, source_map=refs
    )
    assert "proxy" in a.metrics["inventory_days"].formula
    assert "average" in a.metrics["roa"].formula
    assert len(a.metrics["roa"].source_refs) == 3
    assert len(a.metrics["free_cash_flow_growth"].source_refs) == 4
    assert {e.fiscal_year for e in a.metrics["free_cash_flow"].source_refs} == {2025}
    edges = a.evidence_graph["edges"]
    assert len([e for e in edges if e["to"] == "metric:free_cash_flow_growth"]) == 4


@pytest.mark.parametrize(
    ("claim", "quote", "page"),
    [
        (
            "Management identified a material weakness",
            "Management identified no material weakness",
            "",
        ),
        (
            "A material weakness",
            "a material weakness",
            "We did not identify a material weakness.",
        ),
        ("There is a material weakness", "There could be a material weakness", ""),
        ("Revenue increased 25%", "Revenue increased 15%", ""),
        ("Revenue increased 25 million", "Revenue increased 25 billion", ""),
    ],
)
def test_quote_checks_reject_reversal_clipping_and_changed_amounts(claim, quote, page):
    assert not claim_is_grounded(claim, quote, page or quote)


def test_unsupported_adverse_labels_do_not_trigger_rules():
    pages = {
        1: "Management found no substantial doubt about our ability to continue as a going concern.",
        2: "Customer concentration increased.",
        3: "We identified no material weakness.",
    }
    assert not MockNarrativeProvider().extract({1: pages[1]}, "doc", 2025)
    claim = NarrativeClaim(
        pages[3], "governance_audit", Evidence("doc", 3, pages[3], 2025), "negative"
    )
    accepted, checks = EvidenceVerifier().verify_claims([claim], pages)
    assert not accepted and not checks[0].verified
    review = FinRiskPipeline(ROOT).assess("synthetic", 2025, {}, pages=pages)
    assert not {"BUS_001", "ACC_005"} & {r.rule_id for r in review.triggered_rules}


def test_material_disclosures_get_space_within_four_block_budget():
    selected, _ = excerpts(
        {
            1: "Liquidity management",
            2: "Commercial paper",
            3: "Results of operations",
            4: "Capital expenditures",
            5: "We have substantial doubt.",
            6: "A material weakness.",
        }
    )
    assert {5, 6} <= selected.keys() and len(selected) <= 4


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The company may pursue refinancing during the coming year.", False),
        ("Management completed refinancing last quarter.", False),
        ("The company depends on refinancing to meet its obligations.", True),
    ],
)
def test_refinancing_mentions_need_dependency_evidence(text, expected):
    review = FinRiskPipeline(ROOT).assess("synthetic", 2025, {}, pages={1: text})
    assert ("BUS_003" in {r.rule_id for r in review.triggered_rules}) is expected
