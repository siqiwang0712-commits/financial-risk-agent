"""Download issuer snapshots with SEC host checks and create checksum inventories."""

import csv
import hashlib
import json
import os
import sys
from pathlib import Path

from finrisk.acquire import annual
from finrisk.xbrl import SecClient

from .events import CASES


class Collector(SecClient):
    def __init__(self, root, issuer):
        super().__init__(
            os.environ["FINRISK_SEC_USER_AGENT"], pause_seconds=0.35, max_retries=1
        )
        self.prefix = root / issuer
        self.first = True
        self.panel = root.name == "panel"

    def save(self, ext, data):
        Path(str(self.prefix) + "." + ext).write_bytes(data)

    def submissions(self, cik):
        data = super().submissions(cik)
        self.recent = data["filings"]["recent"]
        self.save("s", json.dumps(data).encode())
        return data

    def companyfacts(self, cik):
        data = super().companyfacts(cik)
        self.save("f", json.dumps(data).encode())
        return data

    def get_bytes(self, url, cache_key=None):
        raw = super().get_bytes(url, cache_key)
        if self.first:
            self.first = False
            self.save("html", raw)
        elif url.endswith("-index.html"):
            self.save("idx", raw)
        else:
            acc = next(
                a
                for a in self.recent["accessionNumber"]
                if a.replace("-", "") == url.split("/")[-2]
            )
            form = self.recent["form"][self.recent["accessionNumber"].index(acc)]
            self.save(
                "ex13"
                if form.startswith("10-K")
                else ("" if self.panel else "q") + acc,
                raw,
            )
        return raw


def main(root):
    root.mkdir(parents=True, exist_ok=True)
    with Path("benchmarks/paired.csv").open() as fh:
        panel = [(r["cik"], r["as_of"], r["accession"]) for r in csv.DictReader(fh)]
    with Path("benchmarks/locked_cases.csv").open() as fh:
        locked = [(r["cik"], r["cutoff"], None) for r in csv.DictReader(fh)]
    for name, cohort in [
        ("panel", panel),
        ("events", [(v[0], v[1], None) for v in CASES]),
        ("locked", locked),
    ]:
        folder = root / name
        folder.mkdir(exist_ok=True)
        for cik, end, acc in cohort:
            client = Collector(folder, cik)
            meta = annual(client, cik, as_of=end)[5]
            if acc and meta["accession"] != acc:
                raise ValueError(f"Annual accession drift for {cik}")
            if not meta["html_sha256"] or any(
                u.get("unavailable") for u in meta["updates"]
            ):
                raise ValueError(f"Source unavailable for {cik}")
            print(name, cik, meta["accession"])
        (folder / "SHA256SUMS").write_text(
            "".join(
                hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n"
                for f in sorted(folder.glob("*.*"))
                if f.is_file()
            )
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
