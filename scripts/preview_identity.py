"""Pin the live checkout separately from the historical release."""

import json
from pathlib import Path

from scripts.generate_v042_runtime_identities import RELEASE, ROOT, build, previous

FILE = ROOT / "research/v050/preview_identity.json"


def current():
    live = build(Path.read_bytes)
    files = set(live["security_boundary_sources"])
    files.update(
        [
            "requirements.lock",
            "pyproject.toml",
            "backend/finrisk/__init__.py",
            "frontend/package.json",
            "frontend/package-lock.json",
            "frontend/components/Online.tsx",
            "frontend/lib/annual.mjs",
            "frontend/lib/project.ts",
            "frontend/requirements.txt",
            "frontend/api/online.py",
            "scripts/verify_online.py",
            "scripts/verify_v060.py",
            "backend/finrisk/intelligence.py", "backend/finrisk/investigation.py",
            "frontend/api/account.py",
            "backend/finrisk/acquire.py",
            "backend/finrisk/online.py",
            "backend/finrisk/resources.py",
            "setup.py",
            "backend/finrisk/gateway.py",
            "backend/finrisk/inline.py",
            "backend/finrisk/reassessment.py",
            "backend/finrisk/sector.py",
            "backend/finrisk/supplements.py",
            "docker-compose.personal.yml",
            "deploy/Caddyfile",
            "scripts/personal_smoke.py",
            "backend/finrisk/report.py",
            "backend/finrisk/xbrl.py",
            "backend/finrisk/filings.json",
            "backend/finrisk/client.py",
            "backend/finrisk/exports.py",
            "backend/finrisk/workspace.py",
            "scripts/workspace.py",
            "frontend/lib/session.ts",
            "frontend/app/api/session/route.ts",
            ".github/workflows/ci.yml",
            "frontend/components/AssurancePanel.tsx",
            "scripts/preview_identity.py",
            "scripts/generate_v042_runtime_identities.py",
        ]
    )
    files.update(
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "backend/finrisk/assurance").glob("*.py")
    )
    files.update(p.relative_to(ROOT).as_posix() for p in (ROOT / "backend/finrisk/accounts").rglob("*.py"))
    return {
        "base": RELEASE,
        "status": "v0.6",
        "research_status": "RESEARCH_ONLY",
        "sources": {f: previous._sha(ROOT / f) for f in sorted(files)},
        "policy": live["assurance_policy"],
        "certificate": live["decision_certificate"],
    }


def check():
    if json.loads(FILE.read_text()) != current():
        raise SystemExit("preview identity drift")


def main() -> int:
    FILE.write_bytes(previous._canonical(current()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
