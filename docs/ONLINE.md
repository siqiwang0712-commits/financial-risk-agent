# Annual SEC review

Open [Analyze](https://financial-risk-agent.vercel.app/analyze), select the provider that issued your key, enter the key and a listed company, then choose **Analyze company**. Prefer an exact ticker if a name is ambiguous. The year selector refers to the calendar year in which the reporting period ends. The service searches recent US GAAP annual filings in USD. The filing link identifies the selected document.

The selected provider receives a bounded excerpt set for up to one billable request. FinRisk rechecks quotations and computes financial indicators separately. A failed provider request can still return the financial review. Check usage before resubmitting after a timeout. Cancel stops the browser response and requests cancellation at stage boundaries. A provider call already under way can finish. The public form clears the key on submission, when you change providers and when you leave the page. Enter a key for each new review.

The first two findings are the highest-weighted triggered rules from distinct categories. Open the remaining findings for the full list. Expand an indicator to inspect the matching filing amounts, dates and XBRL contexts. The saved Apple and Home Depot samples retain their original certificates.

Download all needed files before leaving the page. The PDF summarizes the review. The CSV includes formulas and missing inputs. The JSON contains the frozen inputs and assessment. The certificate binds those two objects, excluding non-material fields under the existing policy. A digest alone does not authenticate the issuer. Read the proposed decision, assurance checks and final action separately. A REVIEW directs a human to check the evidence.

## Deployment

The Vercel project root is frontend. Its Python 3.12 function imports the shared Python package from the immutable Git revision in frontend/requirements.txt. Update that pin after publishing a core change. The wheel carries the same rule and policy files as the checkout. Set FINRISK_SEC_USER_AGENT to the operator's application name and monitored contact email. No operator model credential is needed. Verify GET /api/online returns ready and the exact runtime in frontend/package.json before testing the form. Running Next alone does not launch Python.

POST /api/online requires same-origin JSON with company, year (integer or null), provider (openai or deepseek), key and an Idempotency-Key UUIDv4 header. A bounded NDJSON response carries progress, then one files object containing base64 pdf, csv, json and certificate fields, or an error. No retrieval endpoint or saved public account exists. The gateway caps the request body at 2 KiB, output at 4 MB and model completion at 2,200 tokens. Deduplication, concurrency, ticker caching and SEC pacing are per warm Python process. Replicas do not share counters. For higher traffic add coordinated edge limits and SEC pacing before increasing concurrency.

Use the [private workspace](WORKSPACE.md) for stored reports, review assignments and confidential statements. The [research index](../research/v050/README.md) explains validation scope.

## Check a downloaded record

With the Python package installed in a checkout, run `python -m scripts.verify_online analysis.json certificate.json` using the two downloaded filenames. The command restores integer block numbers before hashing the frozen inputs. It verifies the current policy, certificate, assessment and input digests and checks that each displayed model quote occurs in its cited block. The presentation layer, PDF layout and truth of management statements fall outside this digest check.
