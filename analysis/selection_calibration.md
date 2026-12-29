# Did the probability model add value beyond QQQ?

Both the trend and pooled models chose QQQ for every one of 2,359 possible
entry dates from July 6, 2017 through November 20, 2026. Neither switched
funds or fell back to SPY. Holding QQQ gave the same selections and returns.

| Probability model | Mean forecast | Observed wins | Brier loss |
| --- | ---: | ---: | ---: |
| Frozen QQQ estimate from 2007 to 2016 | 57.78% | 57.52% | 0.24434 |
| Trend | 58.76% | 57.52% | 0.24502 |
| Pooled | 58.42% | 57.52% | 0.24529 |

Lower Brier loss indicates smaller squared probability errors. The small
differences do not establish statistical significance. The 21-session
windows overlap. Each starts at the next open and ends at the 21st close.
The mean QQQ gap was +0.385 percentage points versus SPY after identical
10 basis point costs per side. It is a per-window result, not cumulative.

The replay averages 21 offset models for each of seven alternatives to
SPY, taking the highest probability only above 55%. Each model incorporates
a completed outcome four sessions after its final close to mirror the
December 21 training cutoff for the December 29 forecast. The market trend
uses the latest completed close. Removing the training lag left every
selection unchanged. Historical panels use different providers.

Run python -m analysis.selection_calibration with the archived panels.
Keep the existing forward forecasts intact and use QQQ as an additional
comparison when evaluating any future switching rule.

## Does overnight leadership help time a switch to SPY?

The switching rule underperformed holding QQQ on all 21 schedules, even
at zero cost. It assigned QQQ a lower chance of winning precisely when
QQQ won more often. QQQ beat SPY on 61.55% of the 645 entry dates when
the model selected SPY and 56.01% of the 1,714 dates when it selected QQQ.

For each fund, compound 63 prior close-to-open moves separately from
63 open-to-close moves. Two comparisons against SPY define four groups.
Use the same learner, early training panel, 21 offsets and four-session
outcome delay as above. Average the 21 probability estimates and choose
QQQ above 55%, otherwise SPY. Brier loss rose to 0.24934 versus 0.24434
for the frozen baseline. Lower is better.

| Cost per fill | Schedules ahead of SPY | Median gap vs SPY (pp) | Schedules ahead of QQQ | Median gap vs QQQ (pp) |
| --- | ---: | ---: | ---: | ---: |
| 0 bp | 21/21 | +77.07 | 0/21 | -76.67 |
| 10 bp | 21/21 | +57.26 | 0/21 | -98.45 |
| 30 bp | 17/21 | +16.22 | 0/21 | -136.43 |

These are differences in cumulative returns over roughly nine years.
Each schedule rebalances at the open every 21 sessions and exits at its
final close. Both controls use the same dates and per-fill costs. The
schedules overlap and do not represent 21 independent tests. The median
maximum drawdown at 10 bp was 1.21 points deeper than SPY and effectively
unchanged from QQQ. Holding QQQ explains the apparent advantage over SPY
without requiring the timing rule. Do not promote the switching rule.

Run `python -m analysis.qqq_sessions` with the same two archived panels.
