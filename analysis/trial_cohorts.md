# How much does one strong trial matter?

The historical momentum advantage depended on a few large wins.
Each schedule starts fresh every 63 sessions, reselects after 21 and 42
sessions and compares final wealth against holding SPY. Simulations use
adjusted daily opens and final closes with 10 basis points per fill,
including liquidation. They omit the live quote gates, delayed entry,
loss stop and missed trades. These are arithmetic averages of separate
trials, without compounding across trials.

| History | Trials per schedule | Median win rate | Median mean gap | Positive means | Positive means after removing best trial | After removing worst |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2007–2016 | 38–39 | 46.2% | +0.585 pp | 57/63 | 19/63 | 61/63 |
| July 2017–December 2026 | 36–37 | 43.2% | −1.003 pp | 5/63 | 0/63 | 15/63 |

The 63 starting offsets share history. Each deletion removes exactly one
trial per schedule as a sensitivity check. The winner cannot be identified
in advance. The panels use different historical data sources.

## When DBC was the first pick

Taking the earliest eligible DBC start after each full trial produced
six wins in nine early trials and four in ten recent trials. The recent
mean was +2.442 percentage points, the median was −1.108 and removing
the best trial lowered the mean to −0.637. Shifting the initial search
by up to 62 sessions gave nine or ten recent trials and means after
removing the best from −1.952 to +0.150 points.

Counting every overlapping DBC start instead yielded 484 recent windows
with a −0.194 point mean. Long stretches of DBC leadership contribute
many more observations under this method. Neither selection supports
increasing the paper allocation. The initial pick can change at either
rebalance.

Run python -m analysis.trial_cohorts with the research data available.
