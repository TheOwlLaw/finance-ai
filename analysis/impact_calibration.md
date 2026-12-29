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
