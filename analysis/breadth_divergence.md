# Does narrow market participation justify switching out of QQQ?

The December 28, 2026 close showed a 21-session gain of 3.39% for SPY
and 1.30% for equal-weight RSP. Both gained. The divergence rule would
stay in QQQ. It does not change the DBC paper trial.

On each 21-session rebalance, hold SPY if SPY rose and RSP fell over the
previous 21 sessions. Otherwise hold QQQ. This condition appeared on
184 of 2,510 possible entry dates from 2017 through December 28, 2026.
RSP is a proxy for participation, not a direct count of rising stocks.

## Results across 21 overlapping start schedules

The table shows median cumulative return differences in percentage
points and the number of schedules beating each passive benchmark.
A positive drawdown change means a smaller maximum loss than QQQ.

| Entry period | Cost per fill | vs SPY | Wins | vs QQQ | Wins | Drawdown change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017-2022 | 10 bp | +40.94 | 21 | -0.59 | 7 | 0.00 |
| 2017-2022 | 30 bp | +33.36 | 21 | -6.37 | 1 | 0.00 |
| 2023-2026 | 10 bp | +49.82 | 21 | -1.83 | 9 | 0.00 |
| 2023-2026 | 30 bp | +40.06 | 21 | -6.61 | 8 | 0.00 |
| 2017-2026 | 10 bp | +206.88 | 21 | -8.38 | 9 | 0.00 |
| 2017-2026 | 30 bp | +169.48 | 21 | -36.95 | 5 | 0.00 |

Run python -m analysis.breadth_divergence with SIP daily data access.
Use adjusted prices and the broker calendar, decide after the prior close,
trade at the next open, carry unchanged holdings and exit at each sample's
final close. Apply the stated costs on entry and exit to both benchmarks
and each strategy trade. Drawdown uses daily closing values.

The median result lagged passive QQQ in both subperiods. The historical
lead over SPY alone does not establish a timing advantage. The periods
overlap earlier research and give no independent forward result.
