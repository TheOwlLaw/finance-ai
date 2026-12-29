# Can changing market conditions improve on holding QQQ?

This exploratory model predicts the next 21-session return difference
between QQQ and SPY. Four signals measure 63-session log returns for
QQQ relative to SPY, TLT relative to IEF, GLD relative to DBC and SPY
itself. Divide by daily volatility times the square root of 63, then
apply tanh. Fit ridge regression with penalty 12 and a free intercept.
Each overlapping label gets weight 1/21. Train on the earlier archive
and add each outcome only after its last close. Rebalance at the next
open on each of 21 offset schedules. Hold the current fund when the
predicted advantage is no larger than two fills.

## Replay from April 2017 through December 21, 2026

Median cumulative return differences in percentage points across
overlapping schedules. Both benchmarks pay their own entry and exit costs.

| Cost per fill | Switch only above costs | vs SPY | vs QQQ | Schedules beating QQQ |
| --- | --- | ---: | ---: | ---: |
| 10 bp | Yes | +165.59 | 0.00 | 0/21 |
| 10 bp | No | +145.36 | -25.89 | 1/21 |
| 30 bp | Yes | +167.26 | 0.00 | 0/21 |
| 30 bp | No | +133.30 | -35.23 | 0/21 |

Only six schedules switched at 10 bp and none at 30 bp with the cost
threshold. The 93 dates favoring SPY cover only six non-overlapping
windows in 2022 and 2023. Across those 93 overlapping forecasts QQQ led
by 0.90 points on average despite a predicted 0.11 point shortfall.

December 28 features and training through December 21 give a modeled
QQQ advantage of 0.45 points. The replay gives no reliable reason to
use this estimate for timing. Keep the paper strategy unchanged.
Run python -m analysis.relative_ridge with the local archives.
