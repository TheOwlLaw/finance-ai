# Can broad equity weakness improve the rotation rule?

Stay in SPY unless SPY and at least two of QQQ, EFA and EEM fell over 63 sessions. During weakness, use the existing 126-session momentum selection or, as a separate control, hold cash earning zero. Check every 21 sessions using the previous close and trade at the next open.

All four declined from September 28 to December 28, 2026. The archived adjusted closes show SPY down 3.22%, QQQ down 7.70%, EFA down 4.00% and EEM down 14.34%. The momentum variant selects DBC. This agreement shares inputs with the paper strategy.

| History | During weakness | Ahead of SPY | Median relative wealth change | Median reduction in maximum drawdown | Relative wealth change at triple cost |
| --- | --- | ---: | ---: | ---: | ---: |
| 2007 to 2016 | Momentum | 12/21 | +2.61% | 18.44 pp | -10.08% |
| 2007 to 2016 | Cash | 9/21 | -4.70% | 28.08 pp | -9.01% |
| July 2017 to Dec 28, 2026 | Momentum | 1/21 | -22.08% | 0.46 pp | -27.67% |
| July 2017 to Dec 28, 2026 | Cash | 0/21 | -31.94% | 4.40 pp | -34.09% |

Each history uses 21 overlapping start schedules. Relative wealth change is ending wealth divided by SPY wealth minus one, cumulative over each run. Charge both portfolios 10 basis points per fill, then repeat with 30. Removing each schedule's strongest calendar year of log relative performance left zero winning schedules in either history for either variant. The daily simulation excludes intraday execution constraints.

This exploratory rule improved the newer median compared with [unrestricted rotation](rotation_years.md), but still lagged SPY. Keep it out of the paper trial. Run python -m analysis.equity_gate with the two local price histories.
