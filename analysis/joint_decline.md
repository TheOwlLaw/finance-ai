# Joint stock and Treasury weakness

Run `python -m analysis.joint_decline`. This exploratory filter allows GLD or DBC only when it leads the eight-fund basket with a positive 126-session return and both SPY and IEF fell over 21 sessions. Otherwise it holds SPY. The unrestricted comparator uses the same leader requirement without checking SPY and IEF. Neither changes the paper trial.

Decisions use the previous close, trade at the next adjusted open, and recur every 21 sessions. The final sale is at the last complete block's close. Each entry offset uses the same dates across strategies. Median differences below are annualized percentage points across 21 overlapping schedules. The first two samples use archived Yahoo adjusted history and the last two use Alpaca SIP.

| Sample | vs SPY, 10 bp per fill | vs SPY, 30 bp | vs unrestricted, 10 bp |
| --- | ---: | ---: | ---: |
| 2007–2011 | +0.12 | −0.20 | −4.41 |
| 2012–2016 | 0.00 | 0.00 | +1.93 |
| July 2017–2021 | −0.62 | −1.04 | +8.19 |
| 2022–December 21, 2026 | +2.87 | +1.76 | −7.25 |

## Dependence on 2022

The full July 2017–December 2026 replay gained 0.52 points annually over SPY at 10 bp per fill. Replacing all 2022 scheduled decisions with SPY left a 1.02-point deficit while keeping dates and other decisions fixed. No other single year reversed the sign. Holdings carried into a masked year can remain until the first scheduled rebalance. A separate 2023–2026 replay trailed by 1.78 points annually and beat SPY on only four schedules.

The event check selects the first eligible commodity leader, skips the next 20 entry dates regardless of the filter, then repeats. Just three earlier and eight later windows met both decline conditions. These windows are too sparse for a reliable prediction. The calendar splits and filter were explored after seeing past results.

On December 23, 2026 SPY gained 2.01% over 21 sessions while IEF lost 0.27%. The filter would stay in SPY. That duplicates the existing SPY-over-DBC comparison and provides no independent forward result.
