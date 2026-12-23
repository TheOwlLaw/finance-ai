# Public headline research

Run these read-only checks from the project root with the package installed and the local archives available.

- `python -m analysis.news_receipts research_runs/news-only/headline-timing.sqlite3` compares first receipts. Positive minutes mean the separate collector saw a headline earlier. The continuous sample restarts after ten minutes without a successful poll for that query. It checks only the separate collector. Main trader downtime can still affect the result. One-sided observations may change with the next poll.
- `python -m analysis.policy_clusters` groups reports of a farm bill signing and a China trade truce extension. It prints the first eligible UTC receipt and number of distinct URLs in each fixed 24-hour window. Only first-version RSS headlines received within six hours of their stated publication time qualify. Syndicated URLs can share a source.

The wording rules were developed on December 23, 2026 after reading that day's archive. Those matches are development examples. A cluster measures reporting activity, cannot confirm the underlying event and does not change orders. To evaluate a future forecast, record its direction, instrument, benchmark, entry and exit before observing returns. Use the time the information was actually available.

## December 24 exploratory forecast

Two reports of an extended China trade truce first reached the main archive at 23:20 UTC and 23:23 UTC on December 23. Hypothesis for December 24 only: continued buying of China exposure after the US open will put FXI ahead of SPY from open to close by more than 0.10 percentage points. The hurdle is an assumed 5 basis points per side for FXI against a frictionless benchmark. Overnight moves are excluded. An announcement already reflected in opening prices may produce no intraday advantage.

Run `python -m analysis.truce_forecast` after the scheduled close plus 16 minutes. This compares daily bar prices, without assuming executable fills. It is a single research prediction selected after seeing the headlines. It does not modify the DBC trial or establish a repeatable effect.

## Analyst target timing

Run `python -m analysis.target_delay` to replay previously scored price-target reports. Each scenario assumes the same entry minute for every stock and SPY, five through fourteen minutes after the scheduled open. Alpaca SIP adjusted minute opens are price proxies. Actual orders can experience spreads, delays and partial fills. The exit stays at the original adjusted daily close. Costs are ten basis points per side on stocks and zero on SPY. All cohorts measure long stock returns, including cuts.

The report weights stocks equally within each complete day and weights those days equally. Its ten timing scenarios reuse the same sessions. They do not multiply the sample size. A missing minute or changed daily price stops the replay. Pending groups are listed separately. Results are saved locally under `research_runs/target-delay/`.

As of December 23, 2026, delayed increases averaged +1.26 percentage points over SPY at the open and +0.85 across the entry window. December 21 averaged -0.28 and December 23 averaged +1.98. This retrospective sensitivity check uses only two days and does not authorize trading.
