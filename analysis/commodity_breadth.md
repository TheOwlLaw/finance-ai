# Does commodity breadth help time DBC?

Exploratory study, December 29, 2026. Keep this filter in research.

On December 28, DBC led the 126-session rotation. Only DBA rose over the prior five sessions. On December 29 from 8:36 to 11:45 Central, DBC fell 0.730% and SPY fell 0.333%. DBA, DBB, GLD and USO all declined. These are common minute opening prices from delayed SIP data, separate from paper fills. Morning outcomes were already visible when this hypothesis was formed.

## Historical results when DBC led

| Positive funds over five sessions | Windows | Mean vs SPY | Median vs SPY | Wins |
|---|---:|---:|---:|---:|
| Zero to two | 16 | -1.715 pp | +0.206 pp | 8 |
| Three to four | 15 | +3.298 pp | +0.181 pp | 8 |

The average difference stayed positive when omitting each entry year individually, ranging from 1.215 pp without 2022 to 9.149 pp without 2021. Similar medians and win counts suggest that large moves drove the difference. Only six years had qualifying entries. This is a selected historical sample without independent validation.

Use adjusted daily SIP prices from January 2016 through December 28, 2026. Starting after the lookback, take the first eligible DBC signal and skip the next 20 sessions. Measure next open through 21 sessions later, charging DBC 10 basis points at both entry and exit against frictionless SPY. This event study can select different dates from the paper rebalance schedule.

Without the DBC leadership requirement, the stronger group beat SPY on average in only 2 of 21 starting schedules through 2021 and 14 of 21 in 2022 onward. Schedules overlap each other.

Run python -m analysis.commodity_breadth with the two local archives in research_runs/commodity-breadth.
