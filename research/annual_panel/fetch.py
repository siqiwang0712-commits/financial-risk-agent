"""Acquire public study snapshots once. Never substitute a revised source."""

import json
import os
import shutil
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

from .extract import ROOT, SEC, digest

FFIEC = "https://www.ffiec.gov/npw/FinancialReport/ReturnBHCFZipFiles?zipfilename="


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, sha in json.loads((ROOT / "sources.json").read_bytes()).items():
        path = folder / name
        if path.exists() and digest(path) == sha:
            continue
        if path.exists():
            raise ValueError("Move unrecognized file first: " + str(path))
        contact = os.environ.get("SEC_USER_AGENT", "").strip()
        if "@" not in contact:
            raise ValueError("Set SEC_USER_AGENT to an organization and contact email")
        url = (FFIEC if name.startswith("BHCF") else SEC) + name
        pending = path.with_suffix(".part")
        request = Request(url, headers={"User-Agent": contact})
        with urlopen(request, timeout=180) as response, pending.open("wb") as f:
            shutil.copyfileobj(response, f)
        if digest(pending) != sha:
            raise ValueError("Unexpected archive revision: " + name)
        pending.replace(path)
        print(name, sha, flush=True)
        time.sleep(1)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
