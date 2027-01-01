# How sensitive is the DBC comparison to the start date?

On December 28, 2026 DBC led the 126-session ranking. Its 21-session return was
-1.16% while SPY gained 3.39%. The earlier positive-but-lagging study does
not describe this setup. Here a match requires a DBC lead, a negative DBC
21-session return and a positive SPY return over those same sessions.

| History | Eligible starts | Nonoverlapping holds | First eligible wins | First eligible mean vs SPY | Range of wins | Range of means vs SPY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2007 to 2016 | 28 | 4 | 2 | +11.37 pp | 2 to 3 | +6.28 to +17.61 pp |
| July 2017 to December 21, 2026 | 78 | 6 | 3 | -1.09 pp | 2 to 5 | -4.24 to +9.28 pp |

The first eligible rule takes the earliest possible start after each hold ends.
The ranges consider every way to fit the maximum number of disjoint holds.
They show sensitivity to dates. They are neither confidence intervals nor
tradable results from choosing the best dates in hindsight. The extremes
for wins and means can come from different selections.

Each replay enters at the next open, rotates every 21 sessions using prior
closes, and exits at the close of session 63. Both sides pay 10 basis points
per fill. Daily opens approximate the paper entry window. The replay does
not model intraday stops, rejected orders or actual spreads.

To isolate the opening decision, start in SPY for 21 sessions and then
follow the same rotation. The original strategy's mean advantage over that
alternative ranges from -1.50 to +3.22 points in the earlier panel and
-2.63 to +6.93 in the later panel. Neither panel establishes a dependable
advantage for starting in DBC. Keep the frozen paper comparison unchanged.

Run `python -m analysis.dbc_start_bounds` with the historical panels and
the December 28 cross-market snapshot. This is exploratory analysis selected
after observing the current signal.

## Isolate the opening 21 sessions

The opening allocation alone earned no consistent premium. Measure DBC
against SPY from the next open to the open 21 sessions later. Start at the
first matching date after each exit, allowing reentry at the exit open.
The shorter horizon admits one additional recent start with complete data.

| Entry years | Matching dates | Disjoint wins | Mean excess (pp) | Without best (pp) | Range across maximum-size disjoint samples (pp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2007 to 2016 | 28 | 4/5 | +1.509 | -0.109 | -0.520 to +3.921 |
| 2017 to 2026 | 79 | 5/11 | -0.034 | -1.332 | -1.045 to +2.333 |

Only 9:35 and 9:36 a.m. Eastern had synchronized minute bars for both
funds at every entry and exit in the recent 11 holds. Across all four
combinations of those entry and exit minutes the mean excess ranged from
-0.085 to -0.042 points at 10 basis points per side. Charging DBC 30 basis
points per side while SPY stays at 10 lowered the range to -0.488 to
-0.445 points. The four comparisons reuse the same 11 holds.

The minute replay scales each historical daily open by that minute's
opening trade relative to the corresponding daily open. It does not
reconstruct available bid and ask prices, guarantee a fill or cover the
other eight minutes. No paper rule changes follow from these results.

Run `python -m analysis.dbc_opening_hold --minutes` with the local panels
and SIP market data access. Omit the flag for daily results only.

## Could both funds pass the quote checks?

Run `python -m analysis.dbc_opening_quotes` for the same 11 recent holds.
Four holds lacked DBC quotes on the requested IEX feed. A fifth hold
started April 5, 2022 and failed the DBC spread check at every sampled
second of the May 5 exit window. Excluding it also removes the largest
daily-open winner. The six measurable holds are a selected subset.

| Check interval in seconds | Covered | DBC wins | Mean excess at same dates' opens (pp) | Mean excess using quotes (pp) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 6/11 | 3 | -1.542 | -1.593 |
| 60 | 6/11 | 3 | -1.542 | -1.527 |
| 87 | 6/11 | 3 | -1.542 | -1.530 |
| 159 | 5/11 | 2 | -3.317 | -3.276 |

Starting at 9:35 Eastern, check until just before 9:45. Use the first
passing pair on each date, using only quotes strictly before the check.
Require positive sizes, valid prices, age at most 15 seconds, spread at
most 15 basis points and timestamps within 10 seconds of each other.
Buy at ask, sell at bid and model 10 basis points per fill on both legs.
Use consolidated raw daily opens to apply the adjustment factors implicit
in the historical return panel.

These are fixed polling scenarios with zero submission latency. They
cannot establish fills, actual service timing or the outcome of a delayed
exit. A missing exit remains unpriced. The comparison with all 11 daily
holds mostly reflects sample selection, so it cannot estimate a general
trading cost or justify changing the paper rule.

## What would the paper trial actually hold?

The bid-side exit above is a hypothetical liquidation. The paper trial
values positions at the midpoint before rebalancing. It keeps SPY in the
control account and only sells DBC on a normal rotation if the target
changes. Four of the six measurable dates still selected DBC. The other
two selected EEM and EFA.

Using the first passing quote pair sampled each second, assume an ask-side
entry with the trial's cent-rounded allocation and modeled entry cost.
Compare both positions at their adjusted midpoints before rotation, with
no assumed exit fee. DBC led on three of six scheduled marks. Its mean
gap was -1.587 percentage points. Four additional holds lacked entry data.

On May 5, 2022 the spread prevented a valid opening-window mark on the
remaining hold. The historical signal still selected DBC, so this is
a missing valuation, not evidence of a failed sale. On May 6 the first
passing pair in the same window appeared at 9:40:34 a.m. Eastern.
The target remained DBC and its gap from April 5 was +14.564 points.
That 22-session observation stays separate. The separate same-day check below
examines the next ten minutes on May 5.

Run `python -m analysis.dbc_opening_marks` to reproduce this comparison.

### Same-day follow-up

On May 5, 2022 the first qualifying pair after the opening window
appeared at 9:52:25 a.m. Eastern. DBC led SPY by 12.935 percentage
points using the same April 5 entry and midpoint convention. Across
55 qualifying seconds from 9:45 through 9:54:59, the gap ranged from
12.873 to 13.099 points. These are repeated observations of one hold.
This later mark remains outside the scheduled opening comparison.

For a fixed 60-second polling interval, 45 of 60 possible whole-second
starting offsets caught a valid pair within those ten minutes. The
corresponding counts were 44 of 87 and 55 of 159 at the slower cadences.
These counts assume instantaneous checks with no scheduling jitter.
They describe valuation availability only. They do not imply a fill
or authorize a trade outside the trial window.

Run `python -m analysis.dbc_later_mark` with the historical data access
described above. The search stops after the first ten-minute block
with qualifying quotes. The paper service and its limits are unchanged.

## When did relative returns accrue?

Run `python -m analysis.dbc_attribution` for the first 21 sessions only.
Each fund starts with one dollar at its first adjusted open. Divide
each price change by that fund's entry price and subtract SPY's
contribution from DBC's. The 21 open-to-close moves and 20 intervening
overnight moves sum to the gross holding gap. The prior close to first
open is shown separately and never credited to the position.

| History | Component | Earliest starts mean (pp) | Range of means across maximum disjoint sets (pp) |
| --- | --- | ---: | ---: |
| 2007-2016, 5 holds | Before entry | -0.092 | -0.780 to +1.156 |
| | Overnight | +1.818 | -0.876 to +2.347 |
| | Daytime | +0.147 | -1.167 to +3.641 |
| | Held | +1.965 | -0.236 to +4.366 |
| 2017-2026, 11 holds | Before entry | +0.527 | -0.460 to +1.235 |
| | Overnight | -1.626 | -2.744 to -0.562 |
| | Daytime | +1.597 | +0.682 to +3.844 |
| | Held | -0.029 | -0.996 to +2.502 |

Recent daytime contributions stayed positive on average across start
choices, but the earlier sample allowed either sign. Each row has its
own extrema. The daytime comparison removes SPY overnight moves too.
It cannot establish that trading DBC daily beats holding SPY. Actual
paper orders occur after the open and face spreads. Keep the paper
rule unchanged pending a separate test of executable prices and costs.

## Daily trading versus holding SPY

Run `python -m analysis.dbc_daytime` with access to the historical SIP
feed. This retrospective follow-up used the same 11 recent earliest
nonoverlapping periods. Each day, enter DBC five minutes after open
and exit ten minutes before the scheduled close. Use the first adjusted
minute open within five minutes of each target. Seven of 462 DBC marks
needed a later minute. Reinvest daily with zero overnight cash yield.
Passive SPY and DBC use their own first entry and last exit prices.

| Cost per fill (bp) | Daily DBC return | SPY hold return | Mean gap vs SPY (pp) | Median gap (pp) | Wins vs SPY |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2.220% | 1.370% | +0.849 | -0.036 | 5/11 |
| 2 | 1.365% | 1.330% | +0.035 | -0.855 | 4/11 |
| 5 | 0.095% | 1.269% | -1.174 | -2.069 | 3/11 |
| 10 | -1.985% | 1.168% | -3.152 | -3.982 | 3/11 |

Returns are equal-period means. Gaps use unrounded values. The daily
rule pays 42 modeled fills versus two for each passive hold. At the
trial assumption of 10 basis points per fill it also trailed holding
DBC by 3.214 points. Reject daily switching for this trial. Minute
prints cannot establish executable quotes or fill quality. This sample
was used to develop the idea and provides no independent validation.

## One possible switch after day one

Run `python -m analysis.dbc_day_two`. Start in DBC. If its first
intraday return trails SPY, switch once to SPY on day two and hold
through session 21. Otherwise keep DBC. Include DBC's first overnight
move even on switches. Charge 10 basis points per fill including final
liquidation. Daily prices use adjusted opens and closes. The minute
version uses the delayed marks above for signals and transactions.

| Sample | Switches | Mean vs holding DBC (pp) | Mean vs holding SPY (pp) | Wins vs SPY |
| --- | ---: | ---: | ---: | ---: |
| Earlier daily | 3/5 | -1.974 | -0.012 | 3/5 |
| Recent daily | 6/11 | +0.829 | +0.800 | 7/11 |
| Recent delayed minutes | 5/11 | +0.706 | +0.768 | 5/11 |

The July 20, 2021 decision changed with timing. On delayed marks,
DBC trailed SPY by 1.690 points on average over the remaining 20
sessions after a weak first day and led by 0.890 after other starts.
The switch improved only three of five affected periods versus holding
DBC. Removing its best improvement left an average change of -0.088
points across the remaining ten periods. The earlier sample also
contradicts the proposed switch. Keep this exploratory result outside
paper execution. The two recent rows use identical historical starts.
