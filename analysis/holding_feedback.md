# Learning from prior momentum selections

Run `python -m analysis.holding_feedback` on the archived adjusted bars.
At each 21-session rebalance, compare the last five completed selections
of the same fund with SPY from entry open to final close. Until five
exist, keep the momentum decision. Thereafter substitute SPY if the
fund won fewer than three. Continue observing the original selections
even when skipped. Cash decisions stay in cash.

## Why test this?

Across 21 starting offsets, TLT contributed an average -35.46 log
percentage points to relative wealth in the recent archive. EEM
contributed -11.15 and extra turnover cost -8.18 at 10 basis points
per fill. DBC contributed +8.04. In the earlier archive TLT and EEM
contributed +13.22 and +18.52 respectively. These are additive log
return contributions for the original strategy, separate from the
simple cumulative return differences below.

## Historical results

Median cumulative return differences in percentage points across
21 overlapping schedules. Parentheses count winning schedules. Each
comparison includes terminal liquidation and complete holding periods.

| Sample | Cost per fill | vs original | vs holding SPY |
| --- | ---: | ---: | ---: |
| 2007–2016 | 10 bp | +46.93 (18) | +95.55 (20) |
| 2007–2016 | 30 bp | +37.70 (18) | +48.46 (18) |
| 2017–Dec 28, 2026 | 10 bp | −23.90 (6) | −142.23 (0) |
| 2017–Dec 28, 2026 | 30 bp | −22.52 (6) | −172.51 (0) |
| Recent with earlier history | 10 bp | +55.36 (16) | −71.88 (3) |
| Recent with earlier history | 30 bp | +42.34 (15) | −110.02 (0) |

For the final two rows, initialize every offset with the same complete
21-session selections ending on the last trading day of 2016. Skip
the gap before each recent schedule starts. Only recent trades affect
wealth. Earlier experience changed the comparison with momentum but
failed to beat passive SPY consistently. Retain this as research only.
