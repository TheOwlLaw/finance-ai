# Does momentum depend on a few trading days?

As of December 28, 2026, the 126-session DBC growth factor divided by SPY's was 1.0866. Removing the three largest daily relative gains reduced this ratio to 0.9524. Removing both the three largest gains and three largest losses raised it to 1.1035. The one-sided test penalizes volatile assets.

The proposed rule replaces the selected fund with SPY if its positive relative lead disappears after dropping its three best paired days. Prices on those days remain in all realized performance calculations. Use prior closes, next open entry, 21-session rotation, all 21 starting offsets and 10 basis points per fill.

| Period | Median cumulative gap vs original (pp) | vs SPY (pp) | Offsets improved vs original |
|---|---:|---:|---:|
| 2006–16 | -21.91 | -9.79 | 7/21 |
| 2017–22 | +43.18 | -21.22 | 19/21 |
| 2023–Dec 28, 2026 | -35.37 | -34.25 | 1/21 |

At 30 basis points the switch lost to the original across all recent offsets. These schedules overlap. In the recent period, the original leader beat SPY in 20 of 26 nonoverlapping flagged holds, but only four featured DBC. Looking separately at the first eligible DBC entry after each completed DBC hold, DBC won two of four. The symmetric test left the recent median unchanged and would retain DBC today.

This exploratory test was selected after inspecting the current signal. It gives insufficient reason to override the paper trial. Reproduce with python -m analysis.leader_concentration using local adjusted histories.
