# Should the projected leader be bought early?

Keep the dashboard projection as a scenario. In the recent panel,
buying the projected leader early trailed SPY on every start schedule.

The December 28 snapshot selects DBC. With 21 unchanged future closes
the winner would be QQQ. This projection uses the last 105 observed
returns because 21 older returns would drop out of the 126-session
window. Each historical signal ends before its entry session.

## Current pair

Select the first matching DBC and QQQ disagreement after each completed
hold. Buy at the next open, exit at the 21st close and charge 10 basis
points per side for each fund. Values are mean excess percentage points.

| Panel | DBC wins vs SPY | DBC vs SPY | DBC vs SPY excluding best | QQQ vs DBC |
| --- | ---: | ---: | ---: | ---: |
| 2007 to 2016 | 3/5 | +2.07 | +0.49 | -1.48 |
| July 2017 to December 2026 | 5/8 | +1.45 | +0.07 | -0.73 |

This pair was selected after seeing the current ranking. The 13 events
are too few to estimate reliable odds. In the recent panel a single
hold accounts for almost all the average advantage.

## All scheduled decisions

Start at each of 21 consecutive offsets, rebalance every 21 sessions
and include only full holds. Keep the position when the target remains
unchanged. Apply costs on each fill including initial entry and final
exit. The table shows median cumulative return differences in percentage
points across overlapping schedules. Counts are schedules beating SPY.

| Panel | Cost per fill | Projected vs original | Projected vs SPY | Wins |
| --- | ---: | ---: | ---: | ---: |
| Earlier | 10 bp | -11.95 | +24.45 | 16/21 |
| Earlier | 30 bp | -9.15 | -12.74 | 8/21 |
| Recent | 10 bp | -21.51 | -145.61 | 0/21 |
| Recent | 30 bp | -18.40 | -174.15 | 0/21 |

The earlier and recent panels use different data providers. The recent
panel ends December 21. Start schedules share most of their data.
Run python -m analysis.projected_leader to reproduce both comparisons.
