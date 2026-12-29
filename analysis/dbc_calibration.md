# DBC forecast strength against SPY

Run `python -m analysis.dbc_calibration` with the research data available.
The model adds a cross-market adjustment to the expanding historical mean
of DBC minus SPY returns over 21 sessions. Both forecasts learn only after
the outcome is available. The evaluation covers entries from April 5, 2017
through November 27, 2026 using adjusted open-to-close returns.

Each cell counts schedules with lower mean squared error than the historical
mean, out of 21 starting offsets. Holds within each schedule do not overlap.
Schedules share market history and are not independent replications.

| Absolute adjustment in percentage points | All | Before 2022 | From 2022 |
| --- | --- | --- | --- |
| Below 0.25 | 15 | 21 | 13 |
| 0.25 to below 0.50 | 18 | 18 | 14 |
| 0.50 or more | 11 | 12 | 10 |

For December 29 the forecast moved from -0.614 to -0.786 percentage
points. Restricting the smallest band to negative adjustments reduced
the improved count to 12 overall and 5 from 2022 onward. The latter
subset had only nine observations per schedule at the median.
This directional check is exploratory. Forecast error does not measure
trading profit. Keep the paired paper comparison unchanged and avoid
using adjustment size as a confidence score.
