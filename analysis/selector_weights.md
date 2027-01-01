# Allocating by the last 21 rule selections

Keep the [single-choice selector](selector_votes.md) as the research comparator. The mix beat passive SPY in both historical samples at lower costs but relied heavily on its strongest year. In the later sample it lagged the single-choice rule on every schedule at 10 basis points per fill. The median improvement in maximum drawdown was zero in every sample and cost combination.

| Input archive | Cost per fill | vs SPY | vs SPY without best year | vs QQQ | vs single choice |
|---|---:|---:|---:|---:|---:|
| 2006 to 2016 | 0.10% | +48.55% | -15.60% | -0.79% | -2.20% |
| 2006 to 2016 | 0.30% | +39.21% | -20.60% | -7.02% | -2.55% |
| 2017 to Dec 28, 2026 | 0.10% | +19.45% | -4.80% | -10.38% | -16.89% |
| 2017 to Dec 28, 2026 | 0.30% | +11.45% | -11.18% | -16.71% | -17.26% |

Each cell is the median cumulative percentage change in the ratio of portfolio wealth to comparator wealth across 21 overlapping start dates. The archive years include warmup. After excluding each schedule's strongest calendar year of relative returns, the mix beat SPY on 0 earlier and 5 later schedules at 10 bps. This sensitivity check retains all subsequent decisions.

Every 21 sessions, use the last 21 daily selections among SPY, QQQ and the momentum rule. Each selection evaluates 252 completed sessions with a fixed 10 bps per fill. Use one equal allocation per vote. Combine votes for identical funds, and hold cash when momentum selects cash. The December 28 ballot would allocate 9/21 to QQQ, 7/21 to SPY and 5/21 to DBC. These overlapping selections are not independent estimates of probability.

Rebalance at the next adjusted open and pay costs on changes in position value, including drift. Liquidate on the final close. The 30 bps stress case changes execution costs only. The replay checks SPY and single-choice wealth against the existing independent simulator on each schedule. Histories have informed earlier experiments. No orders or forward rules changed.

Run python -m analysis.selector_weights with the archived price panels.
