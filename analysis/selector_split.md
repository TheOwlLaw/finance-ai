# What happens if half the trial stays in SPY?

Each 63-session replay begins with $50 in SPY and $50 following the [selector](selector_horizon.md). The two allocations drift independently. The passive comparison starts half in SPY and half in QQQ. Each trade costs 0.10% of traded value.

| Period | Allocation | Windows touching $75 | Worst final return | Median drawdown | Median gap vs SPY |
| --- | --- | ---: | ---: | ---: | ---: |
| 2008 to 2016 | Selector | 26 | -41.14% | -7.54% | +0.54 pp |
| 2008 to 2016 | SPY and selector | 18 | -30.22% | -5.87% | +0.27 pp |
| 2008 to 2016 | SPY and QQQ | 62 | -43.54% | -6.21% | +0.65 pp |
| 2018 to 2026 | Selector | 13 | -21.85% | -7.42% | +0.77 pp |
| 2018 to 2026 | SPY and selector | 40 | -24.80% | -6.58% | +0.39 pp |
| 2018 to 2026 | SPY and QQQ | 40 | -24.80% | -6.82% | +0.46 pp |

All 40 recent split breaches occurred in the same windows as the passive mix. Those windows began between December 26, 2019 and February 26, 2020. The sample contains 2,184 earlier and 2,049 recent overlapping windows. A breach uses the combined value at a daily close before final liquidation. The simulation continues through breaches and cannot measure intraday stops.

The split halves every return gap against SPY by construction, preserving its sign. It reduced typical drawdowns but increased recent severe losses. At 0.30% costs the recent split breached in 43 windows versus 14 for the selector. Keep the paper trial unchanged.

Run python -m analysis.selector_split with both local archives.
