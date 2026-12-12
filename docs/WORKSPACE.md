# Private financial review

The [public site](https://financial-risk-agent.vercel.app/workbench) serves an offline example. It has no sign-in or document intake. Use an isolated machine for private filings.

## Start locally

Use a POSIX host with Python 3.11 or 3.12, Node 22 or 24, npm and Docker Compose v2. Start in the repository root in a fresh virtual environment.

```sh
python -m pip install -c requirements.lock ".[postgres]"
(cd frontend && npm ci && npm run build)
python -m scripts.workspace --check
python -m scripts.workspace --offline
```

The check inspects local prerequisites without creating credentials, starting a database or testing connectivity to it. The launcher starts a separate Compose PostgreSQL project on loopback port 55432 and runs migrations. Leave port 3000 available for the web interface. The private API reserves 8000 or an available loopback port if 8000 is busy. Use the API URL printed by the launcher for SDK calls. To use an existing dedicated PostgreSQL database, supply DATABASE_URL or DATABASE_URL_FILE and migrate it first with `python scripts/validate_postgres_migration.py`. Back up before migration. The launcher disables HTTP organization bootstrap. Stop with Ctrl-C. The database remains available for the next run. Stop the managed database separately with `docker compose -p finrisk-personal stop postgres`.

Open http://127.0.0.1:3000/workbench and use the contents of the sign-in file shown in the terminal. The launcher creates a private directory at `~/.local/share/finrisk` by default. Keep it private and outside the checkout. Back it up securely with the database. A separate FINRISK_HOME is required for each database. Losing the membership registry can orphan data.

## Preview a trusted PDF before uploading

Run `python -m scripts.workspace --preview-pdf statement.pdf --year 2025` with a trusted searchable PDF and the actual period end year. This prints extracted figures and page numbers in the local terminal without a database, saved case or provider request. Avoid shared terminals or recorded output. Verify the issuer, dates, scale, signs and currency. Reconstructed columns require manual review. For scanned pages, obtain a searchable version first.

## Run a review

1. Select Historical cache, enter AAPL and choose 2023. Confirm the selection and select **Analyze**. The year refers to the calendar year containing the period end.
2. Inspect the decision, review priorities and formulas. This extract supports two indicators. The 2021 example also flags a date conflict. Never infer a probability from these scores.
3. Download a management PDF, metrics CSV, technical JSON or certificate JSON. A saved report reuses the original assessment and policy. The server checks the hashes and assurance record before export. If policy verification fails, investigate the original environment before use. Downloads contain sensitive financial data.
4. Choose the relevant risk area, enter a question and request review. Analysts can assign themselves follow-up work. Reviewers can add findings, move cases through review and attach verified evidence already present in the snapshot. Resolution requires a verified path and supporting evidence. Human notes leave the certificate intact.

A cancelled request may already have committed. Check saved reports before retrying. The interface reports actual request state. It has no simulated progress stages.

## Model and SEC access

For hosted narrative review, provision OPENAI_API_KEY_FILE in a private secret mount and start `python -m scripts.workspace`. OPENAI_API_KEY also works. A terminal prompt is available for a process-only key. Use one method. The local default is gpt-4.1-mini. The server calls the provider only when it has relevant text and permission. A configured key does not prove account entitlement. Rotate the mounted secret and restart. Do not use an untrusted FINRISK_LLM_ENDPOINT.

Set FINRISK_SEC_USER_AGENT to an application name and a monitored contact email for SEC access. Supply a ticker, exact SEC name or CIK. The annual path filters recent 10-K and 10-K/A company facts by accession, USD, filing date and period. Historic comparisons use the previous available consecutive year. Check amendments, calendar alignment and source context. HTML citations identify extracted text blocks. Quarterly analysis, automatic OCR and full inline context reconciliation remain outside this path. SEC failure never silently switches the source.

A searchable PDF requires the issuer and year. Check currency, scale, signs and conflicting columns against the pages. PDF identity is user-confirmed and separate from the SEC registry. Numeric extraction runs locally. Treat saved text, source references, logs, backups and downloaded reports as sensitive. Keep FINRISK_PDF_EXCERPTS unset unless organizational policy authorizes external review. Setting it to 1 permits up to eight short excerpts per extraction, potentially including confidential information. SEC text uses the same excerpt limits. Review the provider's retention terms. The historical cache has no narrative text.

## Operate a private instance

The operator creates a member on restart with `python -m scripts.workspace --offline --member staff --role analyst`. Repeat for other members. Deliver only that member's login file through an approved secret channel. Neither members.json nor a provider secret belongs in a browser. Existing members keep their original roles. Use `--rotate staff` on restart to invalidate both the old sign-in code and underlying FinRisk credential. Remove access by rotating and withholding the replacement. Sessions expire after 30 minutes. Signing out clears the cookie. Rotate immediately if a session or login file leaks.

The launcher is for a trusted local operator. For managed deployments, provision a separate backend principal per person through the existing credential store. On the private Next server only, set FINRISK_WORKSPACE_ORIGIN to the exact HTTPS origin, FINRISK_API_UPSTREAM to the trusted API origin and FINRISK_MEMBERS to a secret JSON mapping lowercase SHA-256 digests of independent 32-byte random base64url sign-in codes to individual FinRisk credentials. Use TLS, isolate the API, preserve Host and Origin, disable request-body and credential logging, restrict upstream hosts and apply login rate limits. Public Vercel deployments disable the session flow. This adapter does not provide SSO or MFA.

Use the existing role matrix. Viewer reads, analyst reads and writes, reviewer reads and reviews, risk manager does both, administrator also manages access. Reads are shared within the tenant. Deploy a separate tenant where records require isolation. Check readiness, storage, permissions, tested restore procedures and retention schedules before onboarding users. There is no automatic retention schedule.

The default worker deadline is 60 seconds per analysis stage. Configure FINRISK_ANALYSIS_TIMEOUT_SECONDS, FINRISK_MAX_UPLOAD_BYTES, FINRISK_WORKSPACE_CONCURRENCY (default 4 workers per process, one active analysis per tenant), FINRISK_RATE_LIMIT, FINRISK_LLM_MAX_TOKENS and FINRISK_LLM_MAX_RETRIES as appropriate. Configure provider-side spending limits. Request counts and reported tokens are observations, not invoices. Use one API process for the local workflow. Multiple replicas need shared in-flight coordination to avoid duplicate costs.

## Developer access

Issue a dedicated analyst credential through the server credential store. Keep it in your integration's secret store. Never use a model key as X-API-Key. With FINRISK_ACCESS_KEY set in that integration's environment, the following example needs no live network outside the private instance.

```python
import os
from finrisk import FinRiskClient

client = FinRiskClient(api_key=os.environ["FINRISK_ACCESS_KEY"],
                       base_url="http://127.0.0.1:8000")
result = client.analyze(ticker="AAPL", source="cache", fiscal_year=2021)
result.export_report("report.pdf")
```

Select source="sec" for live annual retrieval. Provide a unique idempotency_key for each intended run and reuse it only for retries of identical input. The client rejects redirects and does not automatically repeat billable requests. See the [API reference](API_REFERENCE.md) for upload and case operations.
