# Should the strategy switch to SPY after a losing trial?

Keep the original paper comparison intact. The switch helped limit recent
drawdowns but failed to beat SPY consistently. As of December 28 the
preceding simulated trial trailed SPY by 11.392 percentage points at 10
basis points per fill, so this alternative would choose SPY.

At each rebalance replay the unmodified momentum rule over the preceding
63 completed sessions, starting fresh at the open and liquidating at the
last close. Replace any fund pick with SPY if the original rule failed
to beat SPY after costs. Preserve cash picks. The inverse switches only
after outperformance. Both observe original picks even when skipping them.

The table shows medians across 63 starting offsets of mean differences
per fresh 63-session trial in percentage points. Positive drawdown changes
mean smaller losses from peaks versus original momentum.

| Period | Cost per fill | vs SPY | vs original | vs inverse | Drawdown change |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2007–2016 | 10 bp | +0.098 | -0.483 | -0.117 | +0.108 |
| 2007–2016 | 30 bp | -0.077 | -0.456 | +0.058 | +0.162 |
| Oct 2017–Dec 2026 | 10 bp | -0.523 | +0.408 | +0.382 | +0.994 |
| Oct 2017–Dec 2026 | 30 bp | -0.768 | +0.544 | +0.486 | +1.099 |

At 10 bp the switch improved mean drawdown on all 63 recent schedules.
Only 10 schedules beat SPY on average and none did after deleting their
best relative trial. The inverse comparison favored the switch on 38
recent schedules and 25 earlier ones. Exposure differs between rules.
The switch replaced 1,239 of 2,203 eligible recent daily signals, so
the comparison cannot isolate timing skill. Schedules share market history.

Run python -m analysis.trial_feedback using the same adjusted bars and
execution assumptions as [the cohort analysis](trial_cohorts.md).
