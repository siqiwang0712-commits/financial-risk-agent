# Annual SEC review

Enter a company name, ticker or SEC CIK at [Analyze](https://financial-risk-agent.vercel.app/analyze). The default request uses no model and requires no key. The directory is filtered in the browser. The selected date identifies the period end of a recent 10-K. The service checks available facts in USD under US GAAP and can select a financial amendment. A period in the list does not guarantee compatible figures.

Open a [financial check](ANNUAL_CHECKS.md) to inspect the rule and the source amounts. A bound answers only that condition. A missing-input threshold leaves the condition open. The liquidity slider holds current liabilities fixed and changes no downloaded data. If frequent submissions have displaced the prior 10-K from the recent filing list, the current annual income period can anchor comparative columns verified against that same filing. When comparative columns are inadequate, the service can fetch one additional prior filing to verify its own amounts. The request fingerprint includes that document when fetched.

Use the language switch to change the main review interface. Source quotations, SEC tags and technical records retain their original language. Recent reports are held in page memory only, up to four including the current report. Compare dates and sector context before comparing companies. Download files before leaving. Clearing history removes the older reports from the page.

For an optional AI check, open the disclosure control on a live report and confirm the provider and cost. The browser sends the CIK, period end year and a fingerprint of the filing and financial inputs. A changed filing stops this follow-up before a model call. The result has its own record and the basic report stays accessible in the same page history until displaced or cleared.

The selected provider receives a bounded excerpt set for up to one billable request. FinRisk rechecks quotations and computes financial indicators separately. A failed provider request can still return the financial review. Check usage before resubmitting after a timeout. Cancel stops the browser response and requests cancellation at stage boundaries. A provider call already under way can finish. The public form clears the key on submission, when you change providers and when you leave the page. Enter a key for each new review.

The page and PDF share a ranked list of up to two priorities from different categories. Related rules within the same scoring family are grouped. Frozen inputs, original signals and certificates remain available. Open the remaining findings for the full list. Expand an indicator to inspect the matching filing amounts, dates and XBRL contexts. The four [archived examples](ANNUAL_CHECKS.md) have new certificates for this annual policy. Download the matching JSON pair together.

Download all needed files before leaving the page. The PDF summarizes the review. The CSV includes formulas and missing inputs. The JSON contains the frozen inputs and assessment. The certificate binds those two objects, excluding non-material fields under the existing policy. A digest alone does not authenticate the issuer. Read the proposed decision, assurance checks and final action separately. A REVIEW directs a human to check the evidence.

## Local use

After the [quick start](../README.md#quick-start), use `python -m scripts.annual` to run both services. The local development UI is at `http://127.0.0.1:3000` and its gateway listens on loopback port 8011. The dev rewrite is limited to that launcher. Stop both with Ctrl-C. The examples work without a configured SEC contact.

## Deployment

The Vercel project root is frontend. Its Python 3.12 function imports the shared Python package from the immutable Git revision in frontend/requirements.txt. Update that pin after publishing a core change. The wheel carries the same rule and policy files as the checkout. Set FINRISK_SEC_USER_AGENT to the operator's application name and monitored contact email. No operator model credential is needed. Verify GET /api/online returns ready and the exact runtime in frontend/package.json before testing the form. Running Next alone does not launch Python.

When eligible public evidence is requested, the [recovery journal](ANNUAL_ARCHITECTURE.md#hosted-validation) stores scoped outcomes, timing, certificate digests and public source references for independent validation. It does not store the complete report, private queries or model credentials.

GET /api/online reports the runtime, basic-query capability and configuration status. GET /api/online?directory=1 serves the public ticker directory and known aliases. POST /api/online requires same-origin JSON and an Idempotency-Key UUIDv4 header. For a basic review send only `{"company":"AAPL","year":null}`. Year is optional. For disclosure review include year, provider (openai or deepseek), key and the filing snapshot returned by the basic review. Older four-field clients can still explicitly submit a paid request without a snapshot. Never log bodies or credentials.

A bounded NDJSON response carries progress, then one files object containing base64 pdf, csv, json and certificate fields, or an error. No retrieval endpoint or saved public account exists. The gateway caps the request body at 2 KiB, output at 4 MB and model completion at 2,200 tokens. Deduplication, concurrency, ticker caching and SEC pacing are per warm Python process. Replicas do not share counters. For higher traffic add coordinated edge limits and SEC pacing before increasing concurrency.

Use the [private workspace](WORKSPACE.md) for stored reports, review assignments and confidential statements. The [research index](../research/v050/README.md) explains validation scope.

## Check a downloaded record

With the Python package installed in a checkout, run `python -m scripts.verify_online analysis.json certificate.json` using the two downloaded filenames. The command restores integer block numbers before hashing the frozen inputs. It verifies the current policy, certificate, assessment and input digests and checks that each displayed model quote occurs in its cited block. The presentation layer, PDF layout and truth of management statements fall outside this digest check.
