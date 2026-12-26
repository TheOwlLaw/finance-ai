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

## Follow-up with market sensitivity

Fit QQQ daily returns against SPY with an intercept on the preceding
126 sessions. Freeze the fit, then average QQQ's return minus its fitted
return on SPY down days over the next 63 sessions. Select QQQ for positive
surprises above numerical tolerance and SPY otherwise. This follow-up
reuses the historical sample after inspecting the original results.

With one extra trading session between signal and entry, the 2024–2026
median gap against SPY was +7.76 points at 10 basis points per side and
+2.65 at 30. The corresponding gaps against the passive mix were +5.39
and −0.26. Across the full history the higher-cost version lagged the
mix by 36.97 points. Keep this experimental.

The December 22 close produced a negative surprise and a forecast that
SPY would beat QQQ from the December 24 open through January 26 close.
Run `python -m analysis.downside_trial` on the registering PC to score
completed sessions using the saved inputs and equal 10 basis point costs
per side. A tie fails. Choosing SPY can only match SPY in this block.
The trial measures a directional prediction and submits no orders.

## Dependence on a single holding period

Run `python -m analysis.downside_risk` to reconstruct daily equity for
the delayed rule. Each schedule must match the original block calculation
for both the strategy and SPY. Drawdowns use daily closes and initial
capital, so intraday losses could be larger.

For each schedule, replace one QQQ block at a time with SPY, recompute
switching costs, and retain the most damaging substitution or the original
path if none hurts. This hindsight stress test asks how much the result
depends on one decision. It is not an executable trading rule.

| Sample | Cost per side | Median maximum drawdown | SPY drawdown | Median lead after substitution | Still ahead |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017–2023 | 0.10% | −28.56% | −33.79% | +28.08 pp | 21/21 |
| 2024–Dec 2026 | 0.10% | −22.77% | −18.75% | −1.70 pp | 10/21 |
| 2024–Dec 2026 | 0.30% | −22.77% | −18.75% | −6.47 pp | 4/21 |
| Full | 0.10% | −28.56% | −33.79% | +67.28 pp | 21/21 |

In the recent sample at 0.10%, 14 of the 21 most consequential holding
periods included May 12, 2026. The overlap does not attribute the gains to
that day alone. All 21 recent schedules had deeper drawdowns than SPY.
Keep the rule in research while collecting prospective observations.
