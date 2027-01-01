# Does a lead matter after accounting for relative volatility?

The December 28 ranking selected DBC over SPY. Its log price ratio gained 0.0830 over 126 sessions, compared with realized variation of 0.1967. This filter would have chosen SPY. It was developed after the December 29 entry, which is excluded from these results.

At each close, rank funds by the paper strategy's 126-session return. Compute the daily log changes of the leader's price divided by the runner-up's price. Keep a positive leader if the sum of those changes exceeds the square root of the sum of their squares. Otherwise hold SPY. Preserve cash when no return is positive. This threshold measures consistency, not statistical significance.

| History | Strong minus weak, 21-session gap | Filter beat SPY at 10 bps | Filter beat SPY at 30 bps |
|---|---:|---:|---:|
| Aug 2006 to Dec 2015 | -1.521 pp | 0/21 | 0/21 |
| Jul 2016 to Dec 2021 | +0.917 pp | 11/21 | 5/21 |
| Jan 2022 to Dec 2026 | -1.063 pp | 3/21 | 2/21 |
| Jul 2016 to Dec 2026 | +0.009 pp | 4/21 | 3/21 |

For the first column, exclude SPY and cash selections. Within each schedule, subtract the mean subsequent excess return of weak leaders from that of strong leaders. Both the fund and SPY incur 10 basis points per side for each observation. Report the median across schedules.

The last two columns compare compounded returns with passive SPY. Both enter at the next adjusted open, pay when changing holdings and liquidate after the last complete 21-session period. Schedules offset by one session share most observations. The last row overlaps the previous two and keeps one continuous schedule.

The relationship reversed across periods. Keep this rule out of paper execution. Reproduce with python -m analysis.relative_variation using the early-cycle Yahoo Finance and later Alpaca SIP archives.
