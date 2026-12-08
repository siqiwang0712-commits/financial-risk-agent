# Annual panel and event checks

[paired.csv](paired.csv) fixes the 109 issuer IDs, accession numbers, dates and official URLs. The original company universe includes predecessor Exxon Mobil CIK 34088. No unavailable issuer was dropped. The first pass retained the prior conflict treatment and an undirected acquisition proxy. Its [results](first_pass.csv) are development data. The second pass uses explicit disclosure precision and directional candidate value.

For each arm the initial financial inputs and as-of cutoff are identical. Initial has zero follow-up verifications. Static checks the first indexed candidate in ledger order. Adaptive ranks candidates by the change a supported direction could produce in the bound plus severity and dimension weight, discounted by candidate count. Both have one verification unit. Reference allows ten. All arms have the same initial indexing cost. One unit verifies a candidate rule, not one network request or equal token spend. The reference is not ground truth. The normal product budget is four. Timings exclude download latency and paid inference.

## Replay

Use the [collector](collect.py) with a real SEC contact in FINRISK_SEC_USER_AGENT and an empty directory outside the repository. Public filings and mutable SEC feeds are not redistributed. Archive the cache with its checksums. If the accession has aged out of recent submissions, use the original snapshot. A new download cannot establish byte-for-byte identity with a previous capture.

```sh
python -m benchmarks.collect /data/finrisk
mkdir -p /tmp/v05-src
git archive c5440370afead26a923321f130b456342194133a backend rules config | tar -x -C /tmp/v05-src
PYTHONPATH=/tmp/v05-src/backend python benchmarks/legacy.py /data/finrisk
curl -fS https://www.apple.com/newsroom/pdfs/fy2026q4/FY26_Q4_Consolidated_Financial_Statements.pdf -o /data/finrisk/apple.pdf
python -m benchmarks.replay /data/finrisk/panel /data/finrisk/v05 --workers 2 --output /tmp/panel.csv
python -m benchmarks.events /data/finrisk/events
python -m benchmarks.events /data/finrisk/locked --locked
python -m benchmarks.issuer_check /data/finrisk/apple.pdf
```

The legacy runner must import the archived Python package. Use the replay flag --examples only when deliberately refreshing published bundles. Event replay regenerates the Spirit bundle.

[Issuer cross-check](issuer_check.json) compares USD amounts for two fiscal years to Apple's separately published earnings PDF. Capex uses positive payment magnitude. This is another publication from the same issuer. No independent reviewer supplied labels.

[Development cases](events.csv) include Plug Power, whose quarterly language was used to improve the extractor. [Locked cases](locked_cases.csv) were fixed after engine revision da22b2e. They are a small purposive sample with known public events and historical controls. [Results](locked_results.csv) measure detection of a filed Item 1.03 and enforce its exclusion on the day before filing. Controls concern this event type only. There is no evidence here for predictive accuracy or population-level recall.
