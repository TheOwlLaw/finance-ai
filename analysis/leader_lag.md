# Relative momentum check

On December 23, 2026, DBC led the fixed eight-fund basket over 126 sessions but gained less than SPY over 21 sessions. The research prediction is that SPY beats DBC from the December 24 open through the January 26 close. Score with `python -m analysis.leader_lag_forward` after 16:16 Eastern on January 26, 2027. Both funds use adjusted SIP daily prices and 10 basis points on each side. This comparison shares market exposure with existing studies. It is a single forecast, separate from broker fills.

## Historical sensitivity

Run `python -m analysis.leader_lag`. When the leader gained less than SPY but remained positive over 21 sessions, take the first available next open and hold through the 21st close. Skip overlapping entries. The earlier Yahoo adjusted series and later Alpaca adjusted series have separate warmups.

| Entry sample | Windows | Leader wins | Mean leader minus SPY | Median |
| --- | ---: | ---: | ---: | ---: |
| 2007–2016 | 60 | 27 | −0.347 pp | −0.409 pp |
| July 2017–December 2026 | 57 | 28 | −0.401 pp | −0.354 pp |

Across 21 overlapping rebalance schedules in the later period, switching to SPY on these signals beat the unchanged strategy on 15 schedules at 10 basis points per fill. Exempting DBC from switching still improved 16 schedules. The median cumulative gap against holding SPY was −64.8 percentage points with the full switch rule and −122.03 at 30 basis points. These are differences in cumulative returns over roughly nine years. The schedules reuse the same history. The rule was explored after seeing current conditions and earlier studies, so this is weak evidence for changing the trial.
