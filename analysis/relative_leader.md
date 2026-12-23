# Relative momentum with SPY as the default

Run `python -m analysis.relative_leader`. This exploratory variant keeps SPY unless the positive 126-session leader also beats SPY over both 126 and 21 sessions. A negative recent return can qualify if SPY fell further. Reconsider every 21 trading sessions using only previous closes. Execute at the next adjusted open and sell at the last adjusted close. Hold SPY continuously for the benchmark.

## Historical stress test

Median annualized return differences in percentage points across 21 overlapping start schedules. Each schedule includes only complete 21-session blocks, with matched entry and liquidation dates. Fees apply to each transaction on both sides. The schedules reuse prices and do not represent independent trials.

| Calendar range | vs SPY at 10 bp | vs SPY at 30 bp | vs original at 10 bp |
| --- | ---: | ---: | ---: |
| 2007–2011 | +6.14 | +2.84 | −7.59 |
| 2012–2016 | −6.69 | −9.60 | +2.96 |
| July 2017–2021 | −10.43 | −13.30 | +6.44 |
| 2022–December 21, 2026 | +9.30 | +6.37 | +2.95 |

The first two periods use the archived Yahoo adjusted series. The last two use Alpaca SIP with separate warmup history. Annualization uses 252 sessions. The trial's live quote filters, opening delay and loss stop are outside this simulation.

## Why the recent result is fragile

At 10 bp, separate annual replays beat SPY at the median in 2022 and 2025 only. In 2026 through December 21, the annualized gap was −8.14 points. The full recent sample also had a median maximum drawdown 3.22 points deeper than SPY.

Replacing DBC decisions with SPY reduced the recent median annualized gap from +9.30 to +3.38. Replacing GLD alone left +2.47. Replacing both left −2.93 and zero winning schedules. These substitutions hold the ranking fixed. Their effects interact through turnover and compounding. They were evaluated after inspecting the recent period.

The result is sensitive to commodity exposure and selected dates. Keep the fixed paper trial unchanged. The December 23 signal would favor SPY under this rule, duplicating the existing 21-session prediction.
