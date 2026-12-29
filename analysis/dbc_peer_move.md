# Does DBC weakness persist after accounting for other commodities?

Research only. Run `python -m analysis.dbc_peer_move` with the local adjusted SIP archives in research_runs/commodity-breadth.

For each session fit DBC open-to-close percentage returns on DBA, DBB, GLD and USO with an intercept over the preceding 63 sessions. Call the day weak if the actual return falls at least one regression standard error below the estimate. Measure the following regular session from open to close against SPY. Group by outcome year. All differences are in percentage points before costs.

| Period | Weak days | Next session vs SPY | Weak minus other days | Approximate 95% interval for difference |
| --- | ---: | ---: | ---: | ---: |
| 2016–21 | 230 | -0.088 | -0.067 | -0.187 to +0.054 |
| 2022–26 through Dec 28 | 190 | -0.115 | -0.130 | -0.297 to +0.037 |

Intervals use 1.96 times the standard error clustered by outcome month. Both include zero. The test covers all available sessions, including days when the rotation would hold other assets. It excludes overnight moves and switching costs. Many other hypotheses have been explored on this history. Keep the trading rule unchanged.

On December 29 the first and last minutes shared by every fund between 8:35 a.m. and 1:30 p.m. Central were 8:36 and 1:00. DBC moved -0.944% between these minute opens versus a peer estimate of -0.857%. This partial window illustrates co-movement only. It cannot establish a full-day signal.
