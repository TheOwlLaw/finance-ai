# Position sizing in 63-session selector trials

At each 21-session decision, scale the [selected holding](selector_horizon.md) by SPY's trailing daily volatility divided by the fund's volatility, capped at 100%. Use 22 prior closes for 21 returns. Cash earns zero. Rebalance even when only the weight changes and charge 0.10% on traded value. On December 28, 2026 this would place 72.35% in QQQ and leave the rest in cash.

| History | Allocation | Windows closing at or below $75 | Worst final return | Median drawdown | Median gap vs SPY | Beat SPY |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2008 to 2016 | Full | 26 of 2,184 | -41.14% | -7.54% | +0.54 pp | 54.3% |
| 2008 to 2016 | Scaled | 11 of 2,184 | -36.49% | -6.17% | 0.00 pp | 48.3% |
| 2018 to 2026 | Full | 13 of 2,049 | -21.85% | -7.42% | +0.77 pp | 58.1% |
| 2018 to 2026 | Scaled | 0 of 2,049 | -18.02% | -5.90% | -0.25 pp | 45.9% |

A crossing means at least one daily close at or below $75 from an initial $100 before final liquidation. Continue the replay after a crossing. The lowest scaled closing value was $61.14 in the earlier history and $76.67 in the newer one. Peak-to-trough drawdown can exceed 25% even when the account stays above $75. Intraday stops and actual fills could produce different outcomes.

At 0.30% costs, the newer scaled strategy beat SPY in 45.1% of windows and still had zero closing breaches. Lower downside came with weaker performance against SPY. Keep this exploratory rule separate from the frozen paper trial. The overlapping windows share prices and do not estimate independent loss probabilities.

Run python -m analysis.selector_sizing using both archived histories.
