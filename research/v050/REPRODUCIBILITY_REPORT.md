# Reproduction notes

Start from a full Git clone including 6a6f205 and e60abba. A plain source export cannot run the historical Git checks. Use clean Python 3.11 or 3.12 environments. The frozen fitted-model replay requires 3.12.

```sh
python -m pip install -c requirements.lock -e ".[dev,postgres,research]"
python examples/preview.py
python -m research.v050.check
python -m research.v050.design
python -m research.v050.profile_planner
python research/finriskbench/bench.py manifest
python -m research.v050.cases /tmp/filing-cases
python -m scripts.verify_v042 --ci
ruff check backend tests scripts research
python scripts/validate_postgres_migration.py
pytest --cov=finrisk --cov-report=term-missing --cov-fail-under=90
(cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build)
```

Use a disposable empty database via DATABASE_URL before migration or pytest. The local instance used PostgreSQL 16.2 on loopback, separate from CI's PostgreSQL 17. Migrations were rerun, repository restart and credential rotation exercised, and a separate process-level shutdown/restart retained and verified a locally tenant-bound Ford certificate. No Docker daemon was available.

The read-only preview check regenerates E6–E8, calibration counts and bounds, all three certificates and benchmark scores. It ignores generated bundle IDs and creation timestamps only after certificate validation. Numeric replay uses 1e−12 relative and 1e−14 absolute tolerance. Direct inverse-beta Monte Carlo endpoints avoid SciPy root solver last-digit drift across locks. Run python -m research.v050.run to overwrite development JSON and the deterministic SVG. Frozen study files are never targets. Download the public archive linked in the [sample comment](https://github.com/siqiwang0712-commits/financial-risk-agent/issues/9#issuecomment-7385225862) separately, then run python -m research.v050.provider_check PATH. Only the exact pinned ZIP is accepted.

[Local profile](local_profile.json) records individual timed runs with tracemalloc enabled. At 8 tests and 256 worlds with three purchases, DP and uncached enumeration both reached .375. DP used about .59 s and 191 kB peak traced Python allocations, versus 2.32 s and 20 kB. Timing is a single machine observation under concurrent load. Neither process RSS nor service throughput is measured.

Wheel verification used uv build --wheel, a fresh isolated venv with the research extra and requirements.lock, and python -I with the absolute demo path from outside the checkout. A production Next.js build served the [bundled synthetic Workbench](workbench.png) locally. A headless browser opened the Assurance tab and expanded evidence fragility. The screenshot documents UI behavior only.
