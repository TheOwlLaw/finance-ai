# Does resilience on down days predict QQQ leadership?

**Decision — keep out of automatic trading.** From 2024 through December
17, 2026, the signal selected QQQ on just five daily observations, all in
July and August 2025. Sixteen of 21 monthly schedules stayed in SPY throughout.
The other five each held QQQ for one block and all five lagged SPY.

At each decision close, compute the mean QQQ return minus SPY return on
days when SPY fell within the last 63 sessions. Buy QQQ at the next open
if positive, otherwise hold SPY. Reconsider every 21 sessions. Charge
each purchase and sale, including initial entry and final liquidation.

| Sample | Cost per side | vs SPY | vs passive mix | vs QQQ |
| --- | ---: | ---: | ---: | ---: |
| 2017–2023 | 0.10% | +23.03 | +1.17 | −90.40 |
| 2024–Dec 2026 | 0.10% | 0.00 | 0.00 | −5.07 |
| Full | 0.10% | +36.14 | +9.52 | −154.62 |
| Full | 0.30% | +20.17 | −6.46 | −171.33 |

Figures are median **cumulative percentage-point differences** across
21 overlapping start offsets. Each offset retains complete blocks only.
The passive mix starts with the fraction of blocks spent in QQQ, known
only in hindsight, and holds both funds. It helps separate timing from
exposure. The offsets share most of their data and are not independent
trials. These retrospective comparisons cannot establish future returns.

Run `python -m analysis.downside_leadership` using the local chip leadership
panel. Input digest for this run was
`50b4aab3db4a0dab86558fa65c7664fd16b390564af46ec8295f961673e8bd78`.
