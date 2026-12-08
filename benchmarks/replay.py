"""Paired annual replay on fixed, locally cached SEC filings. No LLM billing."""

import argparse
import csv
import json
import time
from pathlib import Path

from finrisk.acquire import annual
from finrisk.exports import export_response
from finrisk.intelligence import combine, evaluate
from finrisk.investigation import check_record
from finrisk.online import analyze
from finrisk.resources import runtime_data_file
from finrisk.rules import RuleEngine
from finrisk.xbrl import SecClient

EXAMPLES = {
    "320193": "apple",
    "789019": "microsoft",
    "1652044": "alphabet",
    "1018724": "amazon",
    "1045810": "nvidia",
    "104169": "walmart",
    "354950": "home-depot",
    "37996": "ford",
    "34088": "exxon",
    "19617": "jpmorgan",
}


class Cached(SecClient):
    def __init__(self, root, cik):
        self.root = root
        self.cik = cik

    def read(self, ext):
        return (self.root / (self.cik + "." + ext)).read_bytes()

    def submissions(self, cik):
        return json.loads(self.read("s"))

    def companyfacts(self, cik):
        return json.loads(self.read("f"))

    def get_bytes(self, url):
        recent = self.submissions(None)["filings"]["recent"]
        if not url.endswith(
            "/" + recent["primaryDocument"][recent["form"].index("10-K")]
        ):
            raise OSError
        return self.read("html")


def run(root, cik, old, publish):
    client = Cached(root, cik)
    start = time.monotonic()
    r = analyze(client, cik)
    elapsed = time.monotonic() - start
    if not check_record(r):
        raise ValueError("Digest mismatch")
    pdf = export_response(r, "pdf").body
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF")
    if publish and cik in EXAMPLES:
        for kind, ext in (
            ("pdf", "pdf"),
            ("json", "json"),
            ("csv", "csv"),
            ("certificate", "certificate.json"),
        ):
            (
                Path("frontend/public/examples") / (EXAMPLES[cik] + "." + ext)
            ).write_bytes(pdf if kind == "pdf" else export_response(r, kind).body)
    name, y, current, prior, refs, meta, pages = annual(client, cik)
    rules = RuleEngine.from_file(runtime_data_file("rules", "rules.json")).rules
    variants = []
    for blocks, options in [
        ({}, {}),
        (pages, {"generic": True}),
        (pages, {"trust_unverified": True}),
    ]:
        risk = combine(
            *evaluate(rules, current, prior, y, meta, blocks, refs, **options)
        )[0]
        variants.append(risk["rating"])
    legacy = json.loads((old / (cik + ".json")).read_bytes())
    if legacy["filing"]["accession"] != meta["accession"]:
        raise ValueError("Different vintages")
    a = r["risk_assessment"]
    return [
        cik,
        name,
        meta["accession"],
        meta["period"],
        r["industry_analysis"]["name"],
        legacy["assessment"]["final_decision"],
        a["rating"],
        a["score"],
        *variants,
        len(legacy["assessment"]["triggered_rules"]),
        sum(c["status"] == "CLEAR" for c in r["checks"]),
        len(meta["facts"]),
        sum(v["verified"] for v in meta["facts"]),
        round(elapsed, 3),
        meta["url"],
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--examples", action="store_true")
    args = parser.parse_args()
    with Path("benchmarks/paired.csv").open("w") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "cik",
                "company",
                "accession",
                "period",
                "profile",
                "workflow_v05",
                "rating",
                "score",
                "no_disclosure_search",
                "generic_profile",
                "unverified_inputs",
                "old_triggers",
                "clear",
                "facts",
                "matched",
                "seconds",
                "source",
            ]
        )
        for c in sorted(
            args.cache.glob("*.html"), key=lambda x: (x.stem not in EXAMPLES, x.stem)
        ):
            row = run(args.cache, c.stem, args.baseline, args.examples)
            writer.writerow(row)
            out.flush()
            print(c.stem, row[6], flush=True)


if __name__ == "__main__":
    main()
