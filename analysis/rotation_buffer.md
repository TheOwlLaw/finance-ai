# Can fewer switches improve cross-asset momentum?

Keep the current fund when its 126-session gain is positive and its deficit to the leader is no larger than one daily standard deviation of their relative log returns over those sessions. Otherwise follow the original ranking. This is a research replay. It does not modify paper orders.

## Long histories

Use yesterday's close or earlier to decide, trade at the next open and rebalance every 21 sessions. Charge 0.10% on each buy and sell, including a final liquidation. Report medians across 21 overlapping start offsets. Returns are annualized using 252 sessions. Drawdown uses daily closes. A fill is one buy or one sale.

| Archive | Original return | Fewer switches | SPY | Original fills | Revised fills | Revised offsets ahead of SPY |
|---|---:|---:|---:|---:|---:|---:|
| 2007 to 2016 | 6.83% | 6.34% | 6.33% | 86 | 76 | 9 of 21 |
| 2017 to Dec 28, 2026 | 8.42% | 9.33% | 14.06% | 86 | 76 | 0 of 21 |

The median of paired annualized differences against SPY was -0.21 percentage points in the earlier period and -4.71 in the later period. Separate column medians need not come from the same offset. Median drawdown worsened from -30.49% to -31.06% and from -36.91% to -37.84%, respectively. The earlier archive uses Yahoo data and the later one uses SIP data.

## Paper-length checks

Starting from each archive's last session, split outcomes into nonoverlapping 63-session blocks. Each begins with cash, 127 prior closes and three scheduled decisions. The price history used for decisions can overlap earlier blocks. Both versions use the same first pick.

| Archive | Blocks | Decisions changed in | Improved in | Mean return change across all blocks | Revised blocks ahead of SPY |
|---|---:|---:|---:|---:|---:|
| Earlier | 37 | 4 | 1 | -0.333 pp | 14 |
| Later | 37 | 5 | 2 | -0.153 pp | 14 |

Only nine blocks changed, and only three improved. The evidence does not justify changing the running trial. The replay omits spreads, intraday risk checks and the paper account's entry delay. These histories have been reused in strategy development.

Run `python -m analysis.rotation_buffer` to reproduce the tables and sensitivity checks at zero and 30 basis points per fill.
