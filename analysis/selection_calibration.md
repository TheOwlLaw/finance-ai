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
