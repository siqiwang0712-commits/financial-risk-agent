"""Generate deterministic public tables. Keep run-specific latencies outside them."""

import json
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from finrisk.assurance import verify_decision_certificate
from finrisk.assurance.sdk import EvidenceGraph, Node, Scenario, frontier, observe
from finrisk.llm import MockNarrativeProvider
from finrisk.pipeline import FinRiskPipeline

from research.finriskbench.bench import CORPUS, sha

HERE = Path(__file__).parent
OOF = HERE.parent / "strong_tabular_reference/artifacts/oof_predictions.json"
WEB = HERE.parents[1] / "frontend/lib/core.json"
FIELDS = {
    "current_assets": "AssetsCurrent",
    "current_liabilities": "LiabilitiesCurrent",
}


def acquire(row, *, budget=2):
    facts = {}
    nodes = []
    trace = []
    for field, concept in FIELDS.items():
        if len(trace) >= budget:
            break
        start = time.perf_counter_ns()
        at = datetime.now(UTC).isoformat()
        meta = row["fact_provenance"].get(field) or {}
        raw = meta.get("source_row", {})
        end = row["period_end"].replace("-", "")
        value = row["facts"].get(field)
        ok = (
            value is not None
            and raw.get("adsh") == row["accession"]
            and raw.get("tag") == meta.get("concept") == concept
            and meta.get("unit") == raw.get("uom") == "USD"
            and raw.get("ddate") == meta.get("period_end") == end
            and raw.get("qtrs") == "0"
            and raw.get("segments") == raw.get("coreg") == ""
        )
        if ok:
            facts[field] = value
            nodes.append(
                Node(
                    field,
                    "raw",
                    "SEC",
                    row["accession"],
                    row["accepted_at"],
                    row["source_hash"],
                )
            )
        trace.append(
            {
                "action": field,
                "at": at,
                "fee": 1,
                "tokens": 0,
                "retry": 0,
                "ns": time.perf_counter_ns() - start,
                "source": row["accession"],
                "version": row["source_hash"],
                "value": value if ok else None,
                "before": "incomplete",
                "after": "failed"
                if not ok
                else "supported"
                if len(nodes) == 2 and value
                else "incomplete",
            }
        )
        if not ok:
            break
    if len(nodes) == 2 and facts["current_liabilities"]:
        nodes.append(
            Node(
                "ratio",
                "all",
                "SEC",
                row["accession"],
                row["accepted_at"],
                "ratio/1",
                tuple(facts),
            )
        )
    active = EvidenceGraph(tuple(nodes)).active() if nodes else frozenset()
    return facts, active, trace


def build():
    manifest = json.loads((HERE.parent / "finriskbench/manifest.json").read_bytes())
    if sha(CORPUS) != manifest["sources"][CORPUS.name]:
        raise ValueError("cache mismatch")
    rows = json.loads(CORPUS.read_bytes())
    pipeline = FinRiskPipeline(provider=MockNarrativeProvider())
    cases = []
    traces = []
    supported = below = 0
    for r in rows:
        facts, active, trace = acquire(r)
        traces.extend(trace)
        if "ratio" in active:
            supported += 1
            below += int(facts["current_assets"] < facts["current_liabilities"])
        name = r["observation_id"]
        if name in ("aapl-2021", "msft-2022", "f-2023"):
            a = pipeline.assess(
                r["ticker"], r["fiscal_year"], facts, document=r["accession"]
            )
            formal, side = observe(pipeline, a, trace=trace, active=active)
            if not verify_decision_certificate(
                formal["decision_certificate"], pipeline.assurance.policy
            ):
                raise ValueError("invalid partial replay")
            case = json.loads((HERE / "cases" / (name + ".json")).read_bytes())
            if not verify_decision_certificate(
                case["certificate"], pipeline.assurance.policy
            ):
                raise ValueError("invalid full replay")
            cases.append(
                {
                    "id": name,
                    "url": r["source_url"],
                    "accession": r["accession"],
                    "fields": facts,
                    "active": side["active"],
                    "partial": side["formal"],
                    "shadow": side["status"],
                    "full": case["final"],
                    "proposal": case["proposal"],
                    "reasons": case["reasons"],
                    "certificate": case["certificate"]["certificate_hash"],
                }
            )
    candidates = json.loads(OOF.read_bytes())["candidates"]
    count = Counter()
    for group in zip(*candidates.values(), strict=True):
        if len({(v["observation_id"], v["label"], v["cik"]) for v in group}) != 1:
            raise ValueError("unaligned")
        count[group[0]["label"], tuple(int(v["score"] >= 0.5) for v in group)] += 1
    worlds = tuple(
        Scenario(m / count.total(), y, bits) for (y, bits), m in count.items()
    )
    grid = []
    for fees in ((1, 1, 1, 1), (1, 2, 1, 2)):
        for eps in (0.1, 0.2, 0.3):
            for budget in (0.25, 0.5, 1, 1.5, 2, 3):
                for rule in ("exact", "information", "gain", "static"):
                    result = frontier(
                        worlds,
                        fees,
                        budget,
                        eps,
                        paths=((0,), (1,), (2,), (3,)),
                        depth=3,
                        rule=rule,
                    )
                    grid.append(
                        {
                            "fees": list(fees),
                            "epsilon": eps,
                            "budget": budget,
                            "rule": rule,
                            **{
                                k: round(result[k], 8)
                                if result[k] is not None
                                else None
                                for k in ("coverage", "risk", "cost")
                            },
                        }
                    )
    return {
        "schema": "development/2",
        "manifest": sha(CORPUS),
        "models": list(candidates),
        "oof": sha(OOF),
        "n": count.total(),
        "grid": grid,
        "cases": cases,
        "filings": len(rows),
        "firms": manifest["firms"],
        "tasks": sum(manifest["years"].values()),
        "supported": supported,
        "below": below,
        "attempts": len(traces),
    }, traces


if __name__ == "__main__":
    import sys

    data, logs = build()
    content = (
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n"
    )
    if "--check" in sys.argv:
        if json.loads(WEB.read_bytes()) != data:
            raise SystemExit("web data drift")
    else:
        WEB.write_text(content)
        Path(".runtime").mkdir(exist_ok=True)
        Path(".runtime/reads.json").write_text(json.dumps(logs, indent=2))
    print({k: v for k, v in data.items() if k not in ("grid", "cases")})
