# How concentrated was the December 29 momentum signal?

DBC gained 8.925% from June 29 to December 28, 2026, while SPY gained 0.247%. The ratio of the two growth factors rose 8.657%. Removing the five largest daily increases in that ratio leaves a 10.656% decline. The saved paper signal and the historical daily archive agree.

| Date in 2026 | DBC growth relative to SPY |
|---|---:|
| November 5 | +5.233% |
| July 29 | +4.490% |
| July 13 | +3.752% |
| August 10 | +3.560% |
| September 10 | +2.938% |

Removing the best days mechanically reduces performance. To test whether the remaining gain predicts anything, replace a selected fund with SPY when the remaining relative gain is zero or negative. Preserve cash decisions. The choice of five days is exploratory.

## Next 21 trading sessions

Each window uses the prior 127 closes and measures the next open through the close of session 21. Each invested leg pays 0.10% at entry and exit. These are independent hypothetical round trips without spreads, stops or carryover of positions. Each of 21 possible starting offsets gives nonoverlapping windows within that offset. The offsets overlap one another.

| Archive | Original median gap vs SPY | Filtered median gap vs SPY | Offsets improved | Filtered offsets beating SPY |
|---|---:|---:|---:|---:|
| 2007 to 2016 | +0.119 pp | +0.176 pp | 11 of 21 | 16 of 21 |
| 2017 to December 28, 2026 | -0.309 pp | -0.146 pp | 16 of 21 | 5 of 21 |

Each gap is the median across offsets of mean excess return per window. The earlier data use the project's Yahoo history and later data use the SIP archive. The most recent signal has no completed 21-session outcome.

For DBC specifically, the average subsequent gap when the relative lead disappeared was -0.816 pp over 128 earlier rolling windows and +1.305 pp over 294 later windows. When the lead survived, the corresponding gaps were +1.270 pp over 118 earlier windows and -0.889 pp over 204 later windows. These rolling observations heavily overlap. The reversal between periods argues against using this test to override the paper position.

Run `python -m analysis.relative_persistence` with the local archives. No orders are submitted.
