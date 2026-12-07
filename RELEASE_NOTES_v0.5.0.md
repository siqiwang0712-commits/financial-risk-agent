# FinRisk v0.5

7 December 2026 · Source and package version **0.5.0**

[Analyze a company](https://financial-risk-agent.vercel.app/analyze) with a personal OpenAI or DeepSeek key. The review compares annual SEC filings, shows available ratios and risk screens, and connects disclosure excerpts to filing blocks. Download the PDF, CSV, analysis and certificate before closing the page.

[Apple and Home Depot](https://financial-risk-agent.vercel.app/examples) are saved public reports. Both can be inspected without a provider account. Private statements belong in the [workspace](docs/WORKSPACE.md).

## Verification

Run `python -m scripts.verify_v050 --ci` in the locked research environment. The [audit](V050_FINAL_PRODUCT_AUDIT.md) records provider coverage, deployment evidence and known limits. The historical evidence, policy thresholds and certificate schema retain their original versions. Statistical experiments have no decision authority.

The version describes this source tree. Git tags, registry images and independent calibration each require separate evidence. For self-hosting, build from this checkout or use a separately verified image digest.
