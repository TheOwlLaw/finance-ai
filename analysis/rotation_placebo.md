# Did the rotation rule get the timing right?

In the newer history the strategy lost to both passive funds on all 21 start schedules. It also finished behind the median shifted schedule on 13 of 21 starts. The earlier timing advantage did not persist.

| Median across start schedules | 2007 to 2016 | July 2017 to Dec 2026 |
| --- | ---: | ---: |
| Rotation vs SPY | +19.54% | -38.07% |
| Rotation vs QQQ | -22.14% | -57.10% |
| QQQ vs SPY | +53.28% | +45.85% |
| Rotation vs median shifted schedule | +85.57% | -8.32% |
| Fraction of shifted schedules beaten | 84.75% | 44.64% |
| Maximum drawdown, rotation | -30.49% | -36.91% |
| Maximum drawdown, SPY | -55.19% | -33.80% |
| Maximum drawdown, QQQ | -53.40% | -35.00% |

Comparisons use ending wealth ratios minus one with equal starting capital. Each median is computed separately. Drawdown uses daily closing values. Both sides pay 10 basis points per fill. At 30 basis points, rotation versus SPY falls to +0.49% and -46.59% respectively.

For each start, keep only complete 21-session holding periods. This changes the endpoints slightly from the [calendar year analysis](rotation_years.md). Use prior closes for decisions and next opens for trades. For every nonzero circular shift, move the entire list of holdings by that many periods, wrapping at the end. This preserves time in each fund and in cash. Turnover can change at the boundary. Charge each schedule for its actual changes and final liquidation.

The shifts use hindsight and serve solely as timing controls. The schedules overlap and the percentages are descriptive, without independent statistical significance. QQQ was selected for comparison after inspecting historical performance. Its past advantage cannot validate a future allocation. The paper trial remains unchanged.

Run python -m analysis.rotation_placebo using the local histories. Each run checks the original and passive QQQ wealth against daily simulation.
