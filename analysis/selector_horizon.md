# How often did the selector win over a paper-length trial?

The [21-vote rule](selector_votes.md) beat SPY across all 21 long-run schedules at 0.10% per fill. Over the shorter 63-session trial horizon it frequently lagged. It also tied QQQ in over half of both samples.

| History | Reference | Ahead | Tied | Behind | Median gap | Worst gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Feb 2008 to Dec 2016 | SPY | 54.3% | 8.4% | 37.3% | +0.54 pp | -47.67 pp |
| Feb 2008 to Dec 2016 | QQQ | 18.3% | 54.6% | 27.1% | 0.00 pp | -48.73 pp |
| Aug 2018 to Dec 2026 | SPY | 58.1% | 1.3% | 40.6% | +0.77 pp | -22.79 pp |
| Aug 2018 to Dec 2026 | QQQ | 23.3% | 52.3% | 24.4% | 0.00 pp | -34.01 pp |

The selector beat both passive funds in 12.5% of earlier windows and 18.3% of recent windows. Across 63 different starting offsets with nonoverlapping trials within each offset, recent SPY win rates ranged from 43.8% to 72.7%. Tripling fill costs reduced the recent pooled SPY win rate to 56.4%.

## Losses during the trial

Starting with $100, the strategy closed at or below $75 at least once in 26 of 2,184 earlier windows and 13 of 2,049 recent windows. Lowest closing values were $56.26 and $71.53. The worst final returns were -41.14% and -21.85%. A recovery before the last day can conceal a threshold crossing.

These counts describe overlapping windows, so a single selloff can appear many times. The replay tracks closing values before hypothetical exit costs and continues after threshold crossings to measure unrestrained performance. Actual paper monitoring uses broker marks and can stop earlier. The model does not simulate intraday stops or spreads.

Run python -m analysis.selector_horizon with the local price archives. Each window starts flat, selects from prior closes at the next open, rebalances every 21 sessions and liquidates at the 63rd close. Both passive funds pay the same per-fill costs. Results are exploratory and do not change orders.
