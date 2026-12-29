# Commodity filter versus holding SPY

December 29, 2026 | Exploratory replay of the [registered test](breadth_registration.json)

The breadth filter improved on rotation in 395 of 605 affected windows at 10 basis points per fill. It beat both rotation and buy-and-hold SPY at both cost levels in 149 of those 605 windows. Keep the filter in research.

| Cost per fill | Median change vs rotation | Median gap vs holding SPY | Beat rotation and registered SPY | Beat rotation and held SPY |
|---|---:|---:|---:|---:|
| 0.10% | +2.682 pp | -0.473 pp | 179 | 166 |
| 0.30% | +2.650 pp | -1.326 pp | 179 | 149 |

All columns use the 605 affected windows. The other 1,967 windows had identical filtered and original holdings. The registered benchmark pays entry and exit costs every 21 sessions. Holding SPY incurs one entry and one exit over 63 sessions. The added comparison leaves the registered pass condition unchanged.

Each window starts at the next adjusted open after a signal. The three adjacent 21-session periods use only prices through the preceding close for each decision. When DBC leads and fewer than three of DBA, DBB, GLD and USO gained over five sessions, the filter substitutes SPY.

The 2,572 windows from July 6, 2016 through December 28, 2026 overlap heavily and reuse the history that motivated the filter. Taking every 63rd start from the first yields only 41 nonoverlapping windows, nine affected and four beating both rotation and held SPY at 10 basis points. These observations cannot establish a reliable advantage.

Run python -m analysis.breadth_replay with the local adjusted SIP archives.

## Charging only when holdings change

The [turnover replay](breadth_turnover.py) keeps positions across unchanged signals, like the paper trader. It charges each actual change of holding plus a final sale. It still assumes full investment at adjusted opens. Broker fills, leftover cash and intraday stops can differ.

Among the 605 affected windows, 384 beat rotation and 155 beat both rotation and passive SPY at both cost levels. On the first nonoverlapping schedule those counts were six and four out of nine affected windows.

For a longer test, start on each of 21 consecutive sessions and continue for every available complete 21-session period. Each cell below counts how many of the 21 schedules beat passive SPY. The schedules share most market history.

| Period | Original at 10 bps | Filtered at 10 bps | Original at 30 bps | Filtered at 30 bps |
|---|---:|---:|---:|---:|
| 2016 to 2021 | 0 | 0 | 0 | 0 |
| 2022 to 2026 | 21 | 20 | 21 | 19 |
| Entire history | 0 | 4 | 0 | 0 |

Recent excess returns depended heavily on 2025. Reset all asset returns to zero in 21-session periods touching 2025, keeping the original decisions and fees. The 2022 to 2026 median cumulative difference from SPY falls from +63.71 to +0.79 percentage points at 10 bps, and from +41.29 to -11.28 at 30 bps. This measures return attribution only. Prices from 2025 still informed subsequent signals.

Run python -m analysis.breadth_turnover with the same archives. The forward dashboard reports this cost model separately from registered scores.
