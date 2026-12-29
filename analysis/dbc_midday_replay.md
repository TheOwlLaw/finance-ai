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
