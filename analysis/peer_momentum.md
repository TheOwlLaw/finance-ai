# Does momentum survive adjustment for shared moves?

The December 28 signal selects DBC by 126-session return and by mean
daily log return divided by volatility. SPY leads after removing exposure
to the average daily log return of the other seven assets. Estimate each
exposure as the covariance divided by peer variance over the same 126
completed sessions. Subtract exposure times peer returns before scaling.
Keep cash if no score is positive. Trade at the following open and
rebalance every 21 sessions.

Median cumulative excess over buy-and-hold SPY in percentage points.
Each simulation pays 10 basis points per fill including the benchmark.
Counts show how many of 21 overlapping start schedules beat SPY.

| Method | Jan 2007 to Dec 2016 | Jul 2017 to Dec 21, 2026 |
| --- | ---: | ---: |
| Raw | +37.69 (18) | -124.09 (0) |
| Volatility adjusted | -0.21 (10) | -83.10 (3) |
| Peer adjusted | -109.06 (0) | -13.31 (9) |

At 30 basis points the peer method trailed by 123.34 and 68.14 points
respectively. The periods use separate data providers. Start schedules
share observations and cannot be treated as independent trials.

The current three-way ranking occurred in six non-overlapping 21-session
holds, all in the recent period. DBC beat SPY four times, averaging
+1.88 points from entry open to final close after equal costs. Removing
both 2022 observations gives -1.05 points. This subset was chosen after
seeing the current signal. It is too small to resolve the disagreement.

Keep the trial unchanged. Reproduce with python -m analysis.peer_momentum
using the local research archives. These are historical simulations.
