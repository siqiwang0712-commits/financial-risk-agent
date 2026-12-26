"""Allocate verified annual downloads to a bounded review queue. All inputs are local."""

import argparse
import json
from pathlib import Path

from finrisk.review_plan import allocate

from scripts.verify_online import verify


def checked(pairs):
    for path, certificate in pairs:
        record = json.loads(path.read_bytes())
        verify(record, json.loads(certificate.read_bytes()))
        if "scheduling" not in record["certificate"]["component_versions"]:
            raise ValueError("A current annual assessment is required")
        yield record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, required=True)
    parser.add_argument(
        "--pair",
        nargs=2,
        type=Path,
        action="append",
        required=True,
        metavar=("ANALYSIS", "CERTIFICATE"),
    )
    args = parser.parse_args()
    print(
        json.dumps(allocate(checked(args.pair), args.budget), indent=2, allow_nan=False)
    )


if __name__ == "__main__":
    main()
