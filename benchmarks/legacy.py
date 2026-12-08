"""Run with the baseline backend on PYTHONPATH and the panel snapshot on disk."""

import json
import sys
from pathlib import Path

from finrisk.online import analyze
from finrisk.xbrl import SecClient


class Baseline(SecClient):
    def __init__(self, source):
        self.source = source

    def submissions(self, cik):
        return json.loads(self.source.with_suffix(".s").read_bytes())

    def companyfacts(self, cik):
        return json.loads(self.source.with_suffix(".f").read_bytes())

    def get_bytes(self, url):
        recent = self.submissions(None)["filings"]["recent"]
        if not url.endswith(
            "/" + recent["primaryDocument"][recent["form"].index("10-K")]
        ):
            raise OSError
        return self.source.read_bytes()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    (root / "v05").mkdir(exist_ok=True)
    for path in sorted((root / "panel").glob("*.html")):
        r = analyze(Baseline(path), path.stem)
        (root / "v05" / (path.stem + ".json")).write_text(
            json.dumps(r, allow_nan=False)
        )
