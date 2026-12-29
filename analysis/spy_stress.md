# When should the strategy leave SPY?

Hold SPY unless its last close is below its 126-session mean and the
standard deviation of 21 daily returns exceeds that of 126 daily returns.
When both conditions hold, use the existing momentum pick, including cash.
Rebalance every 21 sessions at the next open using completed closes only.

Median cumulative differences in percentage points across 21 overlapping
start schedules at 10 basis points per fill. Positive drawdown differences
mean smaller losses from peak to trough compared with SPY.

| Period | vs SPY | vs momentum | Drawdown difference | Ahead of SPY |
| --- | ---: | ---: | ---: | ---: |
| Jan 2007 to Dec 2016 | +82.66 | +34.94 | +24.82 | 19/21 |
| Jul 2017 to Dec 21, 2026 | -51.81 | +88.43 | +0.46 | 3/21 |

At 30 basis points the median gaps against SPY were +48.82 and -69.11.
The trend-only and volatility-only variants also lagged SPY in the recent
period at both cost levels. Schedules share observations. The two archives
use different data providers. Simulated opening prices differ from the
paper trial's delayed entry.

## December 28, 2026

Both conditions held and the trial selected DBC. Across both samples,
DBC beat SPY in 9 of 17 non-overlapping 21-session holds starting on
the first qualifying open and ending at the 21st close, with equal
10 basis point costs per fill. Mean excess was +0.62 percentage points.
Excluding the six 2022 starts changes the mean to -1.42 points.
This retrospective sensitivity check highlights dependence on one year.
Keep the registered trial unchanged.

Run python -m analysis.spy_stress with the local research archives.
