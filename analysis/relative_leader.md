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

## Timing versus exposure

Run `python -m analysis.rotation_timing` to shift the sequence of 21-session holdings around each historical sample. Each retained shift uses the same number of blocks in each fund and cash, with exactly the same number of buys and sells. Duplicates and the original path are excluded. Compare each schedule to its own median control at 10 bp per transaction, then take the median difference across 21 start dates. Values below are annualized percentage points.

| Sample | Original vs shifted | Relative vs shifted | Relative vs SPY |
| --- | ---: | ---: | ---: |
| 2007–2011 | +10.80 | +3.53 | +6.14 |
| 2012–2016 | +0.09 | −0.64 | −6.69 |
| July 2017–2021 | −8.93 | −5.87 | −10.43 |
| 2022–December 21, 2026 | +9.16 | +11.16 | +9.30 |

The recent relative rule beat a median 86.2% of its shifts, versus 11.8% in the preceding sample. These are descriptive ranks. Shifting uses future holdings, so controls are retrospective and cannot be traded. Overlapping schedules and related shifts prevent treating these ranks as independent probabilities.

For attribution, add the log returns earned in each fund and subtract the corresponding average across shifts. Equal buy and sell counts cancel fee terms. For the recent relative rule, GLD and DBC together contributed a median +8.37 annualized log percentage points versus +0.57 for all other holdings. These medians use a different return scale and comparator from the table, so they cannot be added to reconstruct its values. The signal remains exploratory.
