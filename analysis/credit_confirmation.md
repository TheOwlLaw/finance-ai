# Credit confirmation for defensive positioning

The rule held SPY unless its prior 126-session return was nonpositive
and high-yield credit (HYG) trailed shorter Treasuries (IEI) over at
least two of 5, 21 and 63 sessions. In that case it held IEF for the
next rotation. The backtest uses prior closes, next-open changes every
21 sessions, adjusted bars, final liquidation and 10 basis points per fill.

| Period | Median terminal wealth relative to SPY | Schedules ahead out of 21 |
| --- | ---: | ---: |
| 2008–2009 | +53.36% | 21 |
| 2010–2016 | -8.15% | 2 |
| 2017–2019 | -2.61% | 7 |
| 2020 | -16.57% | 0 |
| 2021–2022 | -13.00% | 3 |
| 2023–December 18, 2026 | -12.76% | 0 |

Each period restarts at 21 offsets with complete rotations only.
Relative wealth divides terminal strategy value by terminal SPY value
and subtracts one. Offsets share market history. These exploratory splits
were selected after reviewing the full panels.

Across 2017–December 18, 2026 the credit check improved on switching to
IEF solely on weak equity momentum in 20 schedules. All 21 still trailed
passive SPY. Median relative wealth was -36.60%, falling to -40.82%
at 30 basis points per fill. Keep this rule outside paper execution.

Run python -m analysis.credit_confirmation using the weekly credit archives.
