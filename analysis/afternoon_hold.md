# Afternoon exposure and turnover

Replay with python -m analysis.afternoon_hold using 63 archived full
sessions from September 17 through December 16, 2026. Buy the sector
breadth pick at the 13:00 Eastern ask. Either sell at the 15:50 bid
and keep cash, hold until the pick changes at a later 13:00, or hold
SPY from 15:50 to the next 13:00. Liquidate at the last 15:50 bid.
Model proportional fees of 10 basis points per fill. No distributions,
interest, additional slippage or taxes. Assume no splits.

| Rule | Fills | Price return after fees | Gap vs holding SPY |
|---|---:|---:|---:|
| Daily | 126 | -13.09% | -4.25 pp |
| Daily SPY | 126 | -14.14% | -5.30 pp |
| Hold until change | 80 | -20.12% | -11.28 pp |
| SPY between | 250 | -28.28% | -19.44 pp |
| Hold SPY | 2 | -8.84% | 0.00 pp |
| Hold RSP | 2 | -2.46% | +6.38 pp |
| Hold QQQ | 2 | -10.88% | -2.04 pp |

The daily rule beat same-hours SPY by 1.05 points but lost to passive
SPY in each of three consecutive 21-session periods after fees. The
historical comparison is exploratory. The dashboard replays separate
forward registrations from December 29 through January 28 and withholds
the cumulative table if any due session lacks verified evidence.
No broker orders are submitted by this comparison.

## What drove the gap against passive SPY?

Across the 63 historical sessions, daily SPY trailed passive SPY by
5.305 percentage points. Replacing daily SPY with the observed mix of
27 QQQ and 36 RSP days in random order added 0.192 points on average.
The actual choice of dates added another 0.859 points. The three
contributions reconcile to the daily rule's -4.254 point gap.

For each prefix of i sessions containing j QQQ picks, average compounded
wealth recursively. The last pick is QQQ in j/i of assignments. In the
remaining assignments use RSP. Both cases multiply the appropriate
previous mean wealth by the current growth factor after spreads and
fees. The comparison uses hindsight to fix the number of picks.

Timing added 0.817, 1.034 and -0.413 points in successive 21-session
blocks. Removing any one session from the full sample left between
+0.423 and +1.200 points. This check does not establish persistence.
A daily split using the observed proportions trailed the rule by 0.859
points, while splitting equally trailed by 0.850. All costs are
proportional with no per-order minimum. The dashboard applies the same
breakdown separately to forward results.
