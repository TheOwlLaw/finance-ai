# Does DBC gain when SPY falls?

At the December 28 close, DBC led SPY over 126 sessions (+8.93% versus +0.25%) but lagged over 63 (-10.97% versus -3.22%). On the 32 SPY down days in the latter window, DBC log returns summed to -0.0794.

Test a switch to SPY when the eight-asset paper strategy selects DBC and this sum is nonpositive. Use only prior closes, next open execution, 21-session holding periods and all 21 starting offsets. Median cumulative return differences below are percentage points after 10 basis points per fill. The offsets overlap.

| Period | Override vs original | Offsets improved | Override vs SPY |
|---|---:|---:|---:|
| 2006–16 | -2.61 | 10/21 | +19.07 |
| 2017–22 | -16.21 | 5/21 | -75.67 |
| 2023–Dec 28, 2026 | 0.00 | 0/21 | +1.21 |

At 30 basis points the respective median differences from the original were -2.88, -15.64 and 0.00. Since 2023 all 14 matching signal dates occurred in December 2026 starting December 8. None has a full 21-session outcome. The recent tie provides no evidence for the switch.

A separate two-fund rule required both positive 63-session relative momentum and positive DBC performance on SPY down days to own DBC, otherwise holding SPY. Its median gap versus SPY at 10 basis points went from +17.00 and +4.99 in the older samples to -48.78 in the latest, losing on every recent offset. The two-fund replay starts earlier after a 64-close warmup. The eight-fund replay requires 127 closes.

Run python -m analysis.dbc_down_days with the local datasets. Results are exploratory. Keep the existing paper trial unchanged.
