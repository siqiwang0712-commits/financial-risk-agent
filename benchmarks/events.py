"""Development cases for disclosed events. No event forecasting or holdout claims."""

import csv
import json
import sys
from pathlib import Path

from finrisk.exports import export_response
from finrisk.online import analyze
from finrisk.xbrl import SecClient

CASES = [
    ("1498710", "2024-11-20", "1.03", "spirit"),
    ("1657853", "2020-05-29", "1.03", ""),
    ("886158", "2023-04-26", "1.03", ""),
    ("1093691", "2023-11-30", "going_concern_doubt", ""),
    ("320193", "2024-06-30", "control", ""),
    ("1318605", "2024-06-30", "control", ""),
]


class Snapshot(SecClient):
    def __init__(self, root, cik, cutoff):
        self.root = root
        self.cik = cik
        self.cutoff = cutoff
        self.recent = self.submissions(cik)["filings"]["recent"]

    def read(self, ext):
        return (self.root / (self.cik + "." + ext)).read_bytes()

    def submissions(self, cik):
        return json.loads(self.read("s"))

    def companyfacts(self, cik):
        return json.loads(self.read("f"))

    def get_bytes(self, url):
        for i, acc in enumerate(self.recent["accessionNumber"]):
            if self.recent["filingDate"][i] > self.cutoff:
                continue
            if url.endswith(
                "/" + acc.replace("-", "") + "/" + self.recent["primaryDocument"][i]
            ):
                form = self.recent["form"][i]
                return self.read(
                    "html" if form == "10-K" else "q" + acc if form == "10-Q" else acc
                )
        raise OSError


def main(root, locked=False):
    cases = CASES
    if locked:
        from hashlib import sha256

        path = Path("benchmarks/locked_cases.csv")
        if (
            sha256(path.read_bytes()).hexdigest()
            != "d661212b587c60f40f845b63e0d41f814ad7ecf9816ff1ce7926c664b533a78f"
        ):
            raise ValueError("Evaluation cohort changed")
        cases = [
            (r["cik"], r["cutoff"], r["target"], "")
            for r in csv.DictReader(path.read_text().splitlines())
        ]
    with Path(
        "benchmarks/locked_results.csv" if locked else "benchmarks/events.csv"
    ).open("w") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "cik",
                "cutoff",
                "target",
                "observed",
                "rating",
                "source",
                "prior_day_includes_notice",
            ]
        )
        for cik, end, target, sample in cases:
            client = Snapshot(root, cik, end)
            try:
                result = analyze(client, cik, as_of=end)
            except (OSError, ValueError, RuntimeError) as error:
                writer.writerow(
                    [
                        cik,
                        end,
                        target,
                        "unavailable",
                        "UNDETERMINED",
                        type(error).__name__,
                        None,
                    ]
                )
                continue
            notices = [
                c
                for c in result["checks"]
                if c["status"] == "TRIGGERED"
                and (
                    c["id"].startswith("SEC_1.03")
                    or "going_concern_doubt" in c["required"]
                )
            ]
            filings = result["filing"]["updates"]
            url = next(
                (v["url"] for v in filings if "1.03" in v["items"]),
                filings[-1]["url"] if filings else result["filing"]["url"],
            )
            early = None
            if target == "1.03" and any("1.03" in v["items"] for v in filings):
                from datetime import date, timedelta

                cutoff = (
                    date.fromisoformat(
                        next(v["filed"] for v in filings if "1.03" in v["items"])
                    )
                    - timedelta(days=1)
                ).isoformat()
                before = analyze(Snapshot(root, cik, cutoff), cik, as_of=cutoff)
                early = any("1.03" in u["items"] for u in before["filing"]["updates"])
                if early:
                    raise ValueError("Future information")
            writer.writerow(
                [
                    cik,
                    end,
                    target,
                    "|".join(c["id"] for c in notices),
                    result["risk_assessment"]["rating"],
                    url,
                    early,
                ]
            )
            if sample:
                for kind, ext in [
                    ("json", "json"),
                    ("certificate", "certificate.json"),
                    ("csv", "csv"),
                    ("pdf", "pdf"),
                ]:
                    Path(f"frontend/public/examples/{sample}.{ext}").write_bytes(
                        export_response(result, kind).body
                    )


if __name__ == "__main__":
    main(Path(sys.argv[1]), "--locked" in sys.argv)
