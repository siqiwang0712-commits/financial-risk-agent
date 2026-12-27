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
            "frontend/components/AnnualReport.tsx",
            "frontend/components/AnnualEvidence.tsx",
            "frontend/components/AnnualChecks.tsx",
            "frontend/components/AnnualInsights.tsx",
            "frontend/lib/validation.json",
            "frontend/lib/selection.json",
            "frontend/lib/review.json",
            "frontend/lib/followup.json",
            "frontend/components/CompanySearch.tsx",
            "frontend/components/Language.tsx",
            "frontend/components/AppHeader.tsx",
            "frontend/app/help/page.tsx",
            "frontend/app/developers/page.tsx",
            "frontend/app/analyze/page.tsx",
            "frontend/app/examples/page.tsx",
            "frontend/app/layout.tsx",
            "frontend/app/styles.css",
            "frontend/next.config.ts",
            "backend/finrisk/annual_brief.py",
            "backend/finrisk/screening.py",
            "backend/finrisk/annual_decision.py",
            "backend/finrisk/annual_sensitivity.py",
            "backend/finrisk/review_plan.py",
            "backend/finrisk/recovery_policy.py",
            "backend/finrisk/prospect.py",
            "backend/finrisk/prospect_exclude.json",
            "backend/finrisk/instance_check.py",
            "backend/finrisk/release_check.py",
            "frontend/api/prospect.py",
            "frontend/vercel.json",
            "backend/finrisk/recovery_validation.py",
            "backend/finrisk/recovery_store.py",
            "backend/finrisk/cash_evidence.py",
            "backend/finrisk/pdf_layout.py",
            "backend/finrisk/agent/frozen.py",
            "backend/finrisk/agent/state.py",
            "backend/finrisk/industry.py",
            "backend/finrisk/industry_2024.json",
            "backend/finrisk/banking.py",
            "backend/finrisk/outlook.json",
            "backend/finrisk/outlook.py",
            "backend/finrisk/peers.json.gz",
            "backend/finrisk/regulatory.json.gz",
            "backend/finrisk/regulatory.py",
            "scripts/build_industry_peers.py",
            "scripts/annual_calibration.py",
            "scripts/check_annual_screens.py",
            "scripts/annual.py",
            "frontend/app/page.tsx",
            "frontend/components/online.css",
            "frontend/lib/annual.d.mts",
            "frontend/lib/annual.mjs",
            "frontend/lib/project.ts",
            "frontend/requirements.txt",
            "frontend/api/online.py",
            "scripts/verify_online.py",
            "scripts/review_queue.py",
            "scripts/verify_v050.py",
            "backend/finrisk/acquire.py",
            "backend/finrisk/metrics.py",
            "backend/finrisk/normalization.py",
            "backend/finrisk/parser.py",
            "backend/finrisk/agent/orchestrator.py",
            "backend/finrisk/tools/registry.py",
            "backend/finrisk/tools/ingestion.py",
            "backend/finrisk/evidence.py",
            "backend/finrisk/pipeline.py",
            "backend/finrisk/facts.py",
            "backend/finrisk/online.py",
            "backend/finrisk/resources.py",
            "setup.py",
            "backend/finrisk/gateway.py",
            "backend/finrisk/inline.py",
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
    return {
        "base": RELEASE,
        "status": "v0.5",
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
