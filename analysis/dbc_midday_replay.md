# DBC midday rule, chronological replay

The rule did not beat SPY after modeled costs. Leave the paper strategy unchanged.

The replay used 162 full sessions from January 2 through December 28, 2026 outside both historical samples used to design the rule. On each date, only earlier observations from the two samples could contribute to a prediction. For each sample, take mornings with the same sign of DBC minus SPY and compute mean subsequent relative returns while excluding one year at a time. Both samples must agree on direction across all exclusions. The historical samples were reused during development, so this is an exploratory check.

Morning returns average matching minute opens 200 minutes apart starting at 8:35 through 8:39 a.m. Central. At least three of the five offsets must have both funds present. Of the 162 sessions, 48 lacked that coverage and 84 had no agreement. The remaining 30 all selected DBC. Neither missing observations nor abstentions count as wins.

## Average DBC minus SPY, in percentage points per forecast

| Price basis | Same 22 dates | All 29 priced dates | Wins on 29 dates |
|---|---:|---:|---:|
| Average minute opens | +0.2021 | Unavailable | Unavailable |
| Quote midpoints | +0.1927 | +0.1226 | 16 |
| Cross DBC spread | +0.1582 | +0.0875 | 15 |
| Include 0.10% per DBC fill | -0.0418 | -0.1124 | 11 |

Minute returns use paired offsets from 12:30 through 12:34 p.m. Central to 140 minutes later. Quotes use fixed 12:30 and 2:50 p.m. Central checkpoints. SPY is a passive midpoint benchmark. The DBC spread comparison uses the entry ask and exit bid. The last row also charges the trial fee assumption. One of 30 calls failed quote validation and is excluded. September accounted for 11 of the 29 priced days. These are separate hypothetical trades, not returns on the existing DBC holding.

Run `python -m analysis.dbc_midday_replay` and `python -m analysis.dbc_midday_cost` with the local archives. Add `--capture` to each for missing replay prices. Neither script submits orders.

## Did the rule select better afternoons?

The timing advantage was small. In six months with both priced calls and priced abstentions, the 27 calls averaged -0.1166 pp versus SPY after costs. Choosing the same number of days randomly within each month had an expected result of -0.1302 pp. The difference was +0.0136 pp per call.

There were 57 eligible signals in months with at least one DBC call. Four lacked usable quotes, including one call and three abstentions. July had two priced calls and no priced abstentions, leaving 51 dates for the timing comparison. Dates lacking a morning signal were excluded. The control computes the hypothetical DBC return for an abstention without treating it as a forecast or trade.

A fixed seed of 20261229 generated 10,000 schedules by sampling without replacement within each month. Each schedule preserved that month's number of calls. Of these, 3,966 matched or exceeded the observed result. The 5th and 95th percentiles were -0.2162 and -0.0449 pp. This is a descriptive comparison. It assumes dates within a month are interchangeable and does not correct for strategy selection or serial dependence.

Run `python -m analysis.dbc_midday_controls` after the replay. Use `--capture` to retrieve missing quotes for comparison dates.
