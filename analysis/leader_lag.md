# Relative momentum check

On December 23, 2026, DBC led the fixed eight-fund basket over 126 sessions but gained less than SPY over 21 sessions. The research prediction is that SPY beats DBC from the December 24 open through the January 26 close. Score with `python -m analysis.leader_lag_forward` after 16:16 Eastern on January 26, 2027. Both funds use adjusted SIP daily prices and 10 basis points on each side. This comparison shares market exposure with existing studies. It is a single forecast, separate from broker fills.

## Historical sensitivity

Run `python -m analysis.leader_lag`. When the leader gained less than SPY but remained positive over 21 sessions, take the first available next open and hold through the 21st close. Skip overlapping entries. The earlier Yahoo adjusted series and later Alpaca adjusted series have separate warmups.

| Entry sample | Windows | Leader wins | Mean leader minus SPY | Median |
| --- | ---: | ---: | ---: | ---: |
| 2007–2016 | 60 | 27 | −0.347 pp | −0.409 pp |
| July 2017–December 2026 | 57 | 28 | −0.401 pp | −0.354 pp |

Across 21 overlapping rebalance schedules in the later period, switching to SPY on these signals beat the unchanged strategy on 15 schedules at 10 basis points per fill. Exempting DBC from switching still improved 16 schedules. The median cumulative gap against holding SPY was −64.8 percentage points with the full switch rule and −122.03 at 30 basis points. These are differences in cumulative returns over roughly nine years. The schedules reuse the same history. The rule was explored after seeing current conditions and earlier studies, so this is weak evidence for changing the trial.

## DBC at the start of a 63-session trial

Run `python -m analysis.dbc_trial_paths`. Start on the first eligible open
after DBC leads the eight funds over 126 sessions and returns less than
SPY but more than zero over 21. Skip subsequent starts until all 63
sessions have elapsed. Recompute the original choice every 21 sessions
using only prior closes. The alternative holds SPY for the first block,
then follows the same decisions. Both pay 10 basis points per fill, carry
unchanged holdings overnight, and sell at the final close. The first
block is also measured separately through its 21st close.

| Sample | Starts | DBC wins over first 21 | Full strategy wins | Mean gap vs SPY | Without best start | SPY first, mean gap vs SPY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2007–2016 | 3 | 3 | 1 | +9.434 pp | -2.655 pp | +7.935 pp |
| July 2017–December 2026 | 9 | 6 | 5 | +2.342 pp | +0.364 pp | +0.849 pp |

In the later period the first block averaged +1.255 pp vs SPY, falling
to -0.381 pp without its best start. The worst full strategy drawdown at
daily closes was 21.61% on the path beginning November 1, 2021. These
results weaken the case for switching away from DBC based on the broader
leader sample alone. The original SPY forecast remains on record.

The condition was selected after seeing the current signal. The small
samples span different data feeds and include clustered commodity cycles.
Adjusted open prices approximate entry. This replay omits the paper
account's intraday entry delay, loss stop, quote filters and fill constraints.
