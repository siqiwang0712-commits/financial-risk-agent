import json

import pytest
from finrisk.assurance.provider import compare_fact
from finrisk.assurance.sdk import AcquisitionPlanner, World, verify_decision_certificate

from research.finriskbench.bench import build, score
from research.v050.cases import generate


def test_provider():
    sec = {
        "provider": "SEC",
        "cik": "0000320193",
        "accession": "0000320193-21-000105",
        "filed": "2021-10-29",
        "period": "2021-09-25",
        "currency": "USD",
        "unit": "USD",
        "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
        "restated": False,
        "value": "365817000000",
        "source": "https://www.sec.gov/Archives/edgar/data/320193/000032019321000105/",
    }
    row = dict(sec, provider="other", value="365817000000.0")
    assert not compare_fact(sec, row)
    assert compare_fact(sec, dict(row, restated=True, value="0")) == (
        "restated",
        "value",
    )
    for bad in [
        dict(row, source="http://localhost"),
        dict(row, value="NaN"),
        dict(row, unit=None),
        dict(row, cik="1"),
        dict(row, extra=1),
        dict(row, source=row["source"] + "../x"),
    ]:
        with pytest.raises(ValueError):
            compare_fact(sec, bad)
    with pytest.raises(ValueError):
        compare_fact(row, row)


def test_cases(tmp_path):
    generate(tmp_path)
    cases = [json.loads(p.read_bytes()) for p in tmp_path.glob("*.json")]
    assert len(cases) == 3
    for c in cases:
        assert c["final"] == "ABSTAIN"
        assert verify_decision_certificate(c["certificate"])
        assert not verify_decision_certificate(
            dict(c["certificate"], final_decision="PASS")
        )


def test_bench():
    tasks, answers, baseline = build()
    assert len(tasks) == 1165
    assert len({(t["cik"], t["company_split"]) for t in tasks}) == 30
    assert score(answers, baseline)["value_unit_error"] == 1 / 1165
    assert (
        score(answers, [dict(r, answer=None) for r in baseline])["value_unit_error"]
        is None
    )
    for rows in [
        baseline[1:],
        baseline * 2,
        [dict(baseline[0], answer={})],
        [dict(baseline[0], answer=dict(baseline[0]["answer"], value="NaN"))],
    ]:
        with pytest.raises(ValueError):
            score(answers, rows)


def test_trace():
    p = AcquisitionPlanner((1, 1), ({0, 1},), (World(1, (1, 1), True),))
    assert [a["action"] for a in p.trace((1, 1), 2, 2)] == [0, 1]
    with pytest.raises(ValueError):
        p.trace((1,), 2, 2)
    with pytest.raises(TimeoutError):
        p.trace((1, 1), 2, 2, timeout=0)


def test_design_and_blanks(tmp_path):
    from research.v050.design import holm, sufficient_n, upper_tail_p
    from research.v050.pilot import agreement, blank, review

    assert sufficient_n(0.03) > sufficient_n(0.05) > sufficient_n(0.08)
    assert upper_tail_p(100, -0.1) == 1
    assert holm(0.03, 0.01) == (0.03, 0.02)
    assert agreement({"x": "yes"}, {"x": "yes"})["kappa"] is None
    assert agreement({"x": "yes"}, {"x": "no"})["adjudicate"] == ["x"]
    assert review([]) == {"manual": 0, "llm": 0, "finrisk": 0}
    blank(tmp_path)
    assert len(list(tmp_path.iterdir())) == 4
    with pytest.raises(FileExistsError):
        blank(tmp_path)
