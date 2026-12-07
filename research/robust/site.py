"""Build a small, attributable snapshot without bundling the entire E4 report."""

import json
from pathlib import Path

from research.finriskbench.bench import CORPUS, sha
from research.finriskbench.interactive import baseline, report
from research.robust.filings import crosscheck
from research.v050.core import acquire

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "frontend/lib/research.json"


def render():
    src = ROOT / "research/e4/public/readme_summary.json"
    a = json.loads(src.read_bytes())
    p = next(r for r in a["primary_comparisons"] if r["hypothesis"] == "P1")
    assert p["n_pairs"] == a["outcomes"]["verified_n"] and (
        p["challenger"],
        p["reference"],
    ) == ("B6", "B0")
    filings = []
    for r in json.loads(CORPUS.read_bytes()):
        _facts, _active, trace = acquire(r)
        filings.append(
            {
                "ticker": r["ticker"],
                "check": crosscheck(r),
                "cik": r["cik"],
                "period": r["period_end"],
                "accession": r["accession"],
                "url": r["source_url"],
                "version": r["source_hash"],
                "values": [t["value"] for t in trace],
            }
        )
    return (
        json.dumps(
            {
                "source": sha(src),
                "p": p,
                "n": a["outcomes"]["cohort_n"],
                "bars": [a["e4a_results"][b]["auroc"] for b in ("B0", "B6")],
                "bench": report(baseline),
                "filings": filings,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    WEB.write_text(render())
