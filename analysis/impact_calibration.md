# Four-hour event calibration

December 13-28, 2026 retrospective sample. Run with python -m analysis.impact_calibration from the project root with the local observer ledger and SIP access. This leaves the live ledger unchanged.

The rule model provides a range for absolute moves. Its midpoint is an experimental point estimate. Compare it with the median absolute move over the previous ten sessions at the same offset from the open, requiring eight valid pairs. Use exact adjusted minute opening prints beginning the minute after estimation. Keep the first estimate per fund, minute and horizon. Exclude overnight windows. Average within each day, then equally across days.

| Fund | Paired windows | Days | Midpoint error (bp) | Median error (bp) | Days median won |
|---|---:|---:|---:|---:|---:|
| SPY | 36 | 4 | 54.84 | 29.82 | 4 |
| XLE | 27 | 4 | 50.98 | 35.79 | 3 |
| XLI | 35 | 4 | 53.70 | 35.66 | 3 |
| SOXX | 17 | 4 | 60.56 | 66.64 | 2 |

Errors are mean absolute errors in basis points. SPY range coverage was 84.72% with mean width 144.82 bp against a mean absolute move of 33.38 bp. Broad ranges can cover most moves while giving poor midpoint predictions. The one-hour sample had only one mark each for three funds.

Windows overlap heavily. This is a diagnostic of magnitude on mapped funds and does not measure direction, causation or attainable profits. Retain the prior-session median as a challenger for additional sessions. Keep trading rules unchanged.

## Forward comparison

Run python -m analysis.impact_forward locally with SIP and observer access. From December 29 through January 28 the process checks every five minutes. It saves forecasts in research_runs/impact-forward-v1 during the twelve hours before each open and skips missed openings. It needs the PC running. The local Windows watchdog checks for a missing process after sign-in and retries launches at most once every five minutes until January 30 UTC.

Each fund gets one-hour and four-hour forecasts starting at each full minute after the open with an endpoint strictly before the close. The first comparator is the prior session at that offset when available. The second is the first matching event midpoint estimated during the preceding minute, retrieved from the observer after close. Only the historical forecasts are frozen by this worker. Outcomes are aligned by row to the forecast file. After a 16-minute delay following the close, missing exact prices remain unscored. Treat each day as one observation per fund and horizon when comparing mean errors across days.
