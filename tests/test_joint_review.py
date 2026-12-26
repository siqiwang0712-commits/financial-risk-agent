import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest
from finrisk import annual_sensitivity
from finrisk.acquire import annual
from finrisk.agent import FinancialRiskAgent
from finrisk.annual_decision import filing_context
from finrisk.domain import Evidence
from finrisk.online import Review
from finrisk.review_plan import schedule
from finrisk.xbrl import SecClient


def example(name):
    return json.loads(Path(f"frontend/public/examples/{name}.json").read_bytes())


@pytest.mark.parametrize(
    "name,n", [("apple", 55), ("microsoft", 66), ("home-depot", 36), ("jpmorgan", 78)]
)
def test_pairs(name, n):
    a = example(name)["assessment"]
    s = a["final_sensitivity"]
    pair = s["pairs"]
    assert pair["completed"] == pair["eligible"] == n
    assert len({tuple(sorted(r["evidence_ids"])) for r in pair["trials"]}) == n
    single = {r["evidence_id"]: r["final_decision_impact"] for r in s["trials"]}
    for r in pair["trials"]:
        assert len(set(r["evidence_ids"])) == 2
        assert r["joint_only"] == (
            r["final_decision"] != a["final_decision"]
            and not any(single[i] for i in r["evidence_ids"])
        )
    assert sum(r["joint_only"] for r in pair["trials"]) == pair["joint_only"]


def test_joint_only_aliases_and_failed_trials(monkeypatch):
    record = example("apple")
    state = SimpleNamespace(
        assurance=record["assessment"]["assurance"], decision="PASS"
    )
    source = {
        k: [Evidence(**e) for e in group]
        for k, group in record["inputs"]["source_map"].items()
    }

    def counterfactual(refs):
        delta = {
            e.source_text
            for k, v in refs.items()
            for i, e in enumerate(v)
            if e != source[k][i]
        }
        assert len(delta) in {1, 2}
        return SimpleNamespace(
            status="DONE",
            assurance=state.assurance,
            decision="PASS" if len(delta) == 1 else "REVIEW",
            assessment=record["assessment"],
            proposed_decision="PASS",
            risk_score=19,
        )

    monkeypatch.setattr(annual_sensitivity, "MAX_PAIRS", 3)
    pairs = annual_sensitivity.evaluate(state, source, counterfactual)["pairs"]
    assert (
        pairs["joint_only"] == pairs["completed"] == 3 and pairs["not_evaluated"] == 52
    )
    empty = annual_sensitivity.evaluate(
        state, source, lambda _: SimpleNamespace(status="FAILED")
    )["pairs"]
    assert (
        empty["not_evaluated"] == 55
        and empty["changes"] is None
        and empty["joint_only"] is None
    )


def test_budget_allocation():
    checks = [
        {"rule": k, "missing": list(v), "status": "open"}
        for k, v in zip("abcd", ("xy", "xz", "w", "y"), strict=True)
    ]
    assert schedule(checks, 0) == []
    assert schedule(checks, 1) == [{"field": "y", "checks": ["a", "d"]}]
    assert {t["field"] for t in schedule(checks, 2)} == {"x", "y"}
    assert schedule(checks, 3) == schedule(checks[::-1], 3)
    with pytest.raises(ValueError):
        schedule(checks, 4)


class Missing(SecClient):
    """Reconstruct a filing with a partial Company Facts index, never contact SEC."""

    def __init__(self, missing, mode, sample="apple"):
        super().__init__("fixture test@example.org")
        self.f = example(sample)["filing"]
        self.missing = missing
        self.mode = mode
        self.calls = []
        self.tags = {
            f["concept"].split(":")[1]: f
            for f in self.f["facts"]
            if f["end"] == self.f["period"]
        }

    def submissions(self, cik):
        f = self.f
        return {
            "cik": cik,
            "sic": f["sic"],
            "name": "Reconstruction",
            "filings": {
                "recent": {
                    "form": ["10-K"],
                    "reportDate": [f["period"]],
                    "filingDate": [f["filed"]],
                    "accessionNumber": [f["accession"]],
                    "primaryDocument": ["report.htm"],
                }
            },
        }

    def concept(self, tag):
        f = self.tags[tag]
        return {
            "units": {
                f["unit"]: [
                    {
                        "form": "10-K",
                        "filed": self.f["filed"],
                        "accn": f["accession"],
                        "fp": "FY",
                        "fy": int(f["end"][:4]),
                        "end": f["end"],
                        "start": f["start"],
                        "val": f["amount"],
                    }
                ]
            }
        }

    def companyfacts(self, cik):
        return {
            "cik": cik,
            "facts": {
                "us-gaap": {
                    k: self.concept(k) for k in self.tags if k not in self.missing
                }
            },
        }

    def get_json(self, url, cache_key=None):
        tag = url.split("/")[-1][:-5]
        assert tag in self.missing
        self.calls.append(tag)
        if self.mode == "offline":
            raise TimeoutError
        value = self.concept(tag)
        row = value["units"]["USD"][0]
        if self.mode == "wrong":
            row["accn"] = "another"
        if self.mode == "conflict":
            row["val"] += 1
        return dict(value, tag=tag, cik=self.f["cik"], taxonomy="us-gaap")

    def get_bytes(self, url):
        rows = ['<root><unit id="usd"><measure>iso4217:USD</measure></unit>']
        for i, (tag, f) in enumerate(self.tags.items()):
            head = (
                f"<startDate>{f['start']}</startDate><endDate>{f['end']}</endDate>"
                if f["start"]
                else f"<instant>{f['end']}</instant>"
            )
            rows.append(
                f'<context id="a{i}"><identifier>{self.f["cik"]}</identifier>{head}</context>'
            )
            sign = ' sign="-"' if f["amount"] < 0 else ""
            rows.append(
                f'<nonFraction contextRef="a{i}" name="us-gaap:{tag}" unitRef="usd"{sign}>{int(abs(f["amount"]))}</nonFraction>'
            )
        return ("".join(rows) + "</root>").encode()


def recover(client):
    name, year, current, prev, refs, meta, _ = annual(client, client.f["cik"])
    agent = FinancialRiskAgent(provider=Review(None, lambda _: None))
    return agent.run(
        name,
        year,
        current,
        prev,
        {},
        meta["url"],
        meta["entity_type"],
        refs,
        annual_context=filing_context(meta),
    )


@pytest.mark.parametrize("mode", ["offline", "wrong", "conflict", "correct"])
def test_avoid_review_only_with_bound_confirmation(mode):
    client = Missing({"InventoryNet"}, mode)
    result = recover(client)
    assert result.decision_bundle
    plan = result.assessment["review_plan"]
    assert client.calls == ["InventoryNet"]
    assert (result.decision == "PASS") == (mode == "correct")
    assert (plan["route"] == "COMPLETE") == (mode == "correct")
    if mode == "conflict":
        assert plan["route"] == "CONFLICT"
    if mode == "correct":
        assert plan["acquisition"][0]["status"] == "VERIFIED"
        assert not plan["tasks"]
    else:
        assert plan["tasks"][0]["field"] == "inventory"


def test_two_requests_can_address_three_checks():
    client = Missing({"InventoryNet", "AssetsCurrent", "NetIncomeLoss"}, "correct")
    result = recover(client)
    assert len(Counter(client.calls)) == len(client.calls) == 2
    assert client.calls[0] == "AssetsCurrent"
    assert result.assessment["review_plan"]["tasks"]
    assert result.decision != "PASS"


def test_measured_learning_orders_live_ties_and_replay_ignores_later_history(tmp_path, monkeypatch):
    from finrisk.online import analyze
    from finrisk.recovery_policy import History, Observation

    from scripts.verify_online import verify

    path = tmp_path / "observations.sqlite"
    monkeypatch.setenv("FINRISK_RECOVERY_DB", str(path))
    db = History(path)
    for n in range(4):
        db.exchange(str(n), "general", [
            ("net_income", Observation(1, 1, 120)),
            ("inventory", Observation(0, 0, 300)),
        ])
    client = Missing({"InventoryNet", "NetIncomeLoss"}, "correct")
    report = analyze(client, client.f["cik"])
    assert client.calls == ["NetIncomeLoss", "InventoryNet"]
    plan = report["assessment"]["review_plan"]
    assert plan["acquisition"][0]["policy"]["estimates"]["net_income"]["n"] == 4
    history = db.exchange("other", "general")
    assert len(history) == 10
    assert sum(success and gain for _, success, gain, _ in history) == 6
    for n in range(4, 16):
        db.exchange(str(n), "general", [
            ("inventory", Observation(1, 1, 1)), ("net_income", Observation(0, 0, 300)),
        ])
    assert verify(report, report["certificate"])
    assert len(db.exchange("other", "general")) == 34


if __name__ == "__main__":
    # Optional paired experiment outside the unit suite. Every call uses local data.
    import csv
    import sys

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        ["issuer", "masked_field", "unavailable", "corroborated_endpoint", "requests"]
    )
    for sample in ("apple", "microsoft", "home-depot"):
        original = Missing(set(), "offline", sample)
        for field in (
            "current_assets",
            "current_liabilities",
            "inventory",
            "operating_income",
            "revenue",
            "operating_cash_flow",
            "capital_expenditure",
            "net_income",
            "total_assets",
        ):
            tags = {tag for tag, f in original.tags.items() if f["item"] == field}
            if tags:
                live = Missing(tags, "correct", sample)
                baseline = recover(Missing(tags, "offline", sample))
                supplemented = recover(live)
                if not baseline.decision_bundle or not supplemented.decision_bundle:
                    raise ValueError("Incomplete recovery experiment")
                writer.writerow(
                    [
                        sample,
                        field,
                        baseline.decision,
                        supplemented.decision,
                        len(live.calls),
                    ]
                )
