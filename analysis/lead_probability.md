# Does a larger lead imply a better chance of beating SPY?

The December 28, 2026 selection led the runner-up by 8.678 percentage points over 126 trading intervals. [Cross-feed agreement](leader_feed.md) supports the ranking calculation. The size of that lead did not reliably improve forecasts of subsequent relative performance.

Use the 2006–2016 adjusted history to train 21 separate logistic regressions, one for each starting offset. Each uses the lead in units of ten percentage points and an intercept, with a unit ridge penalty on both. Compare to an intercept-only fit using the same observations and penalty. Freeze both models before applying them to the separate 2017–December 28, 2026 price history. Both periods warm up independently. Offsets restart with the first eligible history length in each period.

Only score selections other than cash and SPY. Measure the selected fund and SPY from the next adjusted open through the 21st session close with 10 basis points on entry and exit for both. Within each offset, the outcomes do not overlap. Different offsets reuse prices. The evaluation periods have already informed other experiments.

Median probability errors across schedules use the Brier score. Lower is better. A constant 50% scores 0.25.

| Entry cohort | Median observations | Lead model | Intercept only | Schedules beating intercept | Beating 50% |
|---|---:|---:|---:|---:|---:|
| All later entries | 107 | 0.25290 | 0.24984 | 3/21 | 7/21 |
| Through 2022 | 62 | 0.25145 | 0.24866 | 5/21 | 6/21 |
| From 2023 | 45 | 0.25415 | 0.25116 | 10/21 | 6/21 |
| DBC only | 23 | 0.25424 | 0.25020 | 8/21 | 9/21 |

The lead model had higher median error in every cohort. Do not use its output to size trades, veto DBC or report a win probability. This test addresses frequency of wins and leaves their magnitude unmodeled.

Reproduce with python -m analysis.lead_probability using the archived histories.
