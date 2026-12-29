# Does switching into SPY add timing value?

Keep the [feedback rule](trial_feedback.md) outside paper execution.
The available evidence does not establish a timing advantage.

## Matched holdings

For each three-rotation trial, enumerate other orders of its chosen funds.
Only swap SPY substitutions across occurrences of the same original pick.
Keep cash and original SPY picks fixed. Compare with the average alternative
return after costs, then repeat requiring identical trade counts.

| Period | Basis points per fill | Windows matching holdings and trades | Median matched trials per offset | Median mean advantage (pp) | Positive offsets |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2007–2016 | 10 | 509 of 2456 | 8 | -3.832 | 4 of 63 |
| 2007–2016 | 30 | 511 of 2456 | 8 | -3.910 | 5 of 63 |
| 2017–2026 | 10 | 611 of 2258 | 9 | -3.022 | 1 of 63 |
| 2017–2026 | 30 | 608 of 2258 | 9 | -2.992 | 1 of 63 |

This diagnostic uses hindsight. Later picks and switches depend on earlier
returns, so matching them can mechanically favor the alternatives. The
subset excludes trials with no alternative. The 63 offsets reuse dates.

## Delayed decision using only past information

Keep the current momentum pick but apply the switch signal calculated 21
sessions earlier. Skip the first 21 starts for both rules. This comparison
covers all remaining windows and allows fund exposures to differ.

At 10 basis points per fill the delayed version beat SPY on average on
44 of 63 earlier offsets but zero recent offsets. The median average
difference versus SPY fell from +0.326 to -1.404 percentage points.
At 30 basis points the corresponding differences were +0.190 and -1.632.
The delay also trailed the immediate switch on 60 of 63 recent offsets
at 10 basis points.

Run python -m analysis.trial_timing with the archived research bars.
