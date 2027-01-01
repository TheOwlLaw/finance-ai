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

## Earlier dates and timing controls

The rule beat trading any single fund over the same afternoon hours in both 63-session samples. It lost to passive SPY in both after fees. In the earlier sample it also trailed passive SPY before fees. That limits the case for turning this signal into a standalone strategy.

| 2026 full sessions | Breadth | Daily SPY | Daily RSP | Daily QQQ | Passive SPY |
|---|---:|---:|---:|---:|---:|
| June 17 to September 16 | -15.20% | -16.15% | -16.41% | -17.72% | +0.26% |
| September 17 to December 16 | -13.09% | -14.14% | -14.02% | -13.89% | -8.84% |

Each figure is a compounded price return with 0.10% per fill. All daily policies have 126 fills and passive SPY has two. With the spread but no fee, breadth returned -3.82% and -1.42% in chronological order. Passive SPY returned +0.46% and -8.66%. All 126 sessions had usable prices.

### Did the sector counts help time the choice?

Use RSP when at least six of eleven sectors outperform SPY from 9:35 a.m. to noon Eastern, otherwise QQQ. Divide each sample into three consecutive 21-session blocks. Circularly shift the actual sequence of picks separately in each block, preserving each block's counts of RSP and QQQ. Evaluate all 21 cubed combinations against the original quotes, including the unshifted schedule.

| Period | Lead over mean shifted result after fees | Shifts matching or beating rule | Lead by block in pp |
|---|---:|---:|---|
| Earlier | +1.91 pp | 190 of 9,261 | +1.73, +0.25, +0.14 |
| Later | +1.28 pp | 1,431 of 9,261 | +0.82, +1.03, -0.41 |

The combinations reuse prices and are dependent. The counts describe sensitivity to timing and cannot establish independent replication. The earlier sample was collected retrospectively. No paper decision or prospectively recorded call changed.

Run `python -m analysis.breadth_earlier` with a configured SIP connection to collect the earlier archive, then `python -m analysis.breadth_timing` with both archives available.

## Five-session vote and continuous holdings

At 1 p.m. Eastern, take the majority of the five most recent sector signals, including the noon reading that day. Reconsider the position every five full sessions. Hold overnight and switch only when the majority changes. Each switch sells the previous fund at its bid and buys the new one at its ask. Liquidate at 3:50 p.m. Eastern on the final date. This follows the archive's full sessions, so a five-session interval may span more than a calendar week.

The first four sessions supply the initial observations. Test all five offsets for the first purchase. Compare with holding each benchmark over matching dates, including entry and exit fees of 0.10% each. Medians below are across offsets. Gaps use percentage points of cumulative price return. The combined replay carries holdings across the sample boundary.

| Sample | Median fills | Return | vs SPY | vs RSP | vs QQQ | Offsets beating SPY |
|---|---:|---:|---:|---:|---:|---:|
| Earlier 63 | 16 | -4.34% | -6.71 | -3.83 | -2.87 | 0 of 5 |
| Later 63 | 14 | -9.23% | +0.30 | -8.11 | +4.68 | 3 of 5 |
| Combined 126 | 30 | -12.94% | -7.35 | -10.96 | -1.77 | 0 of 5 |

Across the combined sample the median gap against SPY was -5.11 pp even without fees. Using the five-day vote instead of the latest signal on the same decision dates cost a median 1.22 pp at 0.10% per fill.

For each offset the code reconciles the log of final strategy wealth divided by SPY wealth. The median contributions in log percentage points were -0.50 during afternoon windows, -3.76 between them, -0.07 from incremental spread and -2.80 from incremental fees. Between-window exposure includes the last ten minutes of the session, overnight moves and the following morning. These separate medians need not sum to the median total. The result does not support switching to the five-session rule.

Run `python -m analysis.breadth_weekly` with both archives.
