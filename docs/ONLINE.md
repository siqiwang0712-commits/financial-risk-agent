# Using the v0.6 preview

Browse **Examples** without signing in. On a configured deployment, choose **Sign up**, pick a username (3–32 letters a–z, digits or underscores) and a password of at least 12 characters. Store the recovery code separately. There is no email reset. Use **Settings** to change your password, export your data or delete the account.

Open **Analyze** and enter a ticker, company name or CIK. Select a reporting year or the latest annual filing. Choose the provider that issued your key. Optional reuse lasts within the current form. Switching providers clears the key. One bounded request may be billed. If the provider fails, read the deterministic findings and check provider usage before retrying.

Open **History** to revisit reports. Compare companies with similar coverage and fiscal periods. Cancellation is checked between stages. An in-flight provider call can finish. After a disconnect check history before starting a new analysis. Interrupted jobs cannot resume a paid call automatically.

## Scope and deployment

Latest mode includes the most recent available 10-Q or amendment after the annual report and up to four Item 1.03, 2.04 or 4.02 filings from recent submissions. A selected historical year defaults to the annual filing date. Quarterly balance snapshots remain separate from annual flows. Follow the source links before acting on a notice. The web score can change even when the annual statement stays the same.

For your own server follow [the Compose guide](SELF_HOST.md). For Vercel the following configuration applies.

Install with `python -m pip install -e ".[accounts,dev,postgres,research]"`. Set the Vercel root to `frontend`. Install Node dependencies with `npm ci` there. Next alone omits the two Python functions. Deploy both on the same HTTPS origin. Pin the backend revision in frontend/requirements.txt after publishing Python changes.

- Set FINRISK_ACCOUNTS_DATABASE_URL to a direct TLS PostgreSQL connection. The role needs schema creation and migration permissions in finrisk_v06. The fallback is DATABASE_URL. Prefer a separate preview database.
- Set FINRISK_ACCOUNT_SECRET to an independent random secret of at least 40 characters. Keep it stable across instances.
- Set FINRISK_SEC_USER_AGENT to the application name and monitored operator contact. No provider key belongs in deployment settings.

The first account request initializes the schema under an advisory lock. Verify signup, login and cross-account denial in addition to gateway readiness. See [API operations](API_REFERENCE.md). Coordinate SEC pacing and request limits across replicas before increasing traffic. Use the [private workspace](WORKSPACE.md) for confidential filings.

## Check a downloaded record

With the Python package installed in a checkout, run `python -m scripts.verify_online analysis.json certificate.json` using the two downloaded filenames. The command restores integer block numbers before hashing the frozen inputs. It verifies the current policy, certificate, assessment and input digests and checks that each displayed model quote occurs in its cited block. The presentation layer, PDF layout and truth of management statements fall outside this digest check.
