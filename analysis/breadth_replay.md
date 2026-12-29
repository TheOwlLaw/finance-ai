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
