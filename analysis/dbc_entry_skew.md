# How sensitive is the DBC comparison to a one-minute entry delay?

Use the existing nine nonoverlapping historical trial starts where DBC led over 126 sessions but rose less than SPY over the previous 21. Hold both legs through the same adjusted daily close. Apply 10 basis points each way. Reprice the initial entry using archived minute opens relative to each daily open.

Compare simultaneous entries at 9:35 through 9:43 Eastern with one or both legs entering a minute later. Require both funds at both times. This leaves 79 matched minute pairs across nine starts, including seven of nine on December 1, 2017. Minutes within a day share the same eventual outcome.

Changes below are in basis points of DBC return minus SPY return. Average signed changes within each start before averaging across starts. For typical magnitude take the median across starts of the within-start average absolute change. Maximum magnitude uses all minute pairs.

| Close | Delayed leg | Mean change | Typical magnitude | Maximum magnitude | Starts with any reversal |
|---|---|---:|---:|---:|---:|
| First | SPY | -0.41 | 3.19 | 9.47 | 0 |
| First | DBC | +0.04 | 4.10 | 14.25 | 1 |
| First | Both | -0.38 | 6.26 | 14.18 | 1 |
| Session 21 | SPY | -0.42 | 3.17 | 9.68 | 0 |
| Session 21 | DBC | +0.04 | 4.30 | 15.47 | 0 |
| Session 21 | Both | -0.37 | 6.21 | 14.16 | 0 |

Delaying both legs could reverse the first-day winner on December 1, 2017. Delaying DBC alone could do so on November 1, 2021. Keep the paper entry schedule unchanged. The sample is small and minute opens do not capture actual fills, bid-ask spreads, missed orders or partial allocations. Use actual paper fills for the trial score.

Run python -m analysis.dbc_entry_skew after building the local archive with python -m analysis.dbc_trial_minutes.
