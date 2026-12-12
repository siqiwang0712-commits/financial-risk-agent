"""Verify v0.5.1 release metadata and all preserved historical research gates."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from scripts.generate_v042_runtime_identities import RELEASE
from scripts.verify_v041 import run, verify_artifacts

ROOT = Path(__file__).resolve().parents[1]


def verify_release_metadata(root: Path = ROOT) -> None:
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    versions = re.findall(r"^## \[([^\]]+)\]", changelog, re.MULTILINE)
    if not versions or versions[0] != "0.5.1":
        raise SystemExit("newest changelog release must be 0.5.1")
    for relative in (
        "RELEASE_NOTES_v0.5.1.md",
        "PROJECT_STATUS.md",
        "README.md",
        "README.zh-CN.md",
    ):
        if "v0.5" not in (root / relative).read_text(encoding="utf-8")[:1500]:
            raise SystemExit(f"current release documentation drift: {relative}")


def verify_historical_experiments() -> None:
    """Replay the unmodified v0.4.2 harness with its own version of the Agent."""
    with TemporaryDirectory() as directory:
        package = Path(directory) / "backend.zip"
        subprocess.run(
            [
                "git",
                "archive",
                "--format=zip",
                "-o",
                str(package),
                RELEASE,
                "backend/finrisk",
                "config",
                "rules",
            ],
            cwd=ROOT,
            check=True,
        )
        with ZipFile(package) as archive:
            archive.extractall(directory)
        run(
            "bounded derived development experiments (v0.4.2 Agent)",
            [
                sys.executable,
                "-m",
                "research.v042_experiments.run_diagnostics",
                "--check",
            ],
            env={**os.environ, "PYTHONPATH": str(Path(directory) / "backend")},
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ci", action="store_true")
    parser.parse_args()
    verify_release_metadata()
    run(
        "historical synthetic source byte identity",
        [sys.executable, "scripts/generate_v040_development_reference.py", "--check"],
    )
    verify_artifacts(
        "scripts/generate_v042_runtime_identities.py", expected_version="0.5.1"
    )
    verify_historical_experiments()
    print(
        "v0.5.1 release metadata and historical artifacts: PASS (not a release publication)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
