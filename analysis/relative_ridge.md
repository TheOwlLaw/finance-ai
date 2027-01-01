# Can changing market conditions improve on holding QQQ?

This exploratory model predicts the next 21-session return difference
between QQQ and SPY. Four signals measure 63-session log returns for
QQQ relative to SPY, TLT relative to IEF, GLD relative to DBC and SPY
itself. Divide by daily volatility times the square root of 63, then
apply tanh. Fit ridge regression with penalty 12 and a free intercept.
Each overlapping label gets weight 1/21. Train on the earlier archive
and add each outcome only after its last close. Rebalance at the next
open on each of 21 offset schedules. Hold the current fund when the
predicted advantage is no larger than two fills.

## Replay from April 2017 through December 21, 2026

Median cumulative return differences in percentage points across
overlapping schedules. Both benchmarks pay their own entry and exit costs.

| Cost per fill | Switch only above costs | vs SPY | vs QQQ | Schedules beating QQQ |
| --- | --- | ---: | ---: | ---: |
| 10 bp | Yes | +165.59 | 0.00 | 0/21 |
| 10 bp | No | +145.36 | -25.89 | 1/21 |
| 30 bp | Yes | +167.26 | 0.00 | 0/21 |
| 30 bp | No | +133.30 | -35.23 | 0/21 |

Only six schedules switched at 10 bp and none at 30 bp with the cost
threshold. The 93 dates favoring SPY cover only six non-overlapping
windows in 2022 and 2023. Across those 93 overlapping forecasts QQQ led
by 0.90 points on average despite a predicted 0.11 point shortfall.

December 28 features and training through December 21 give a modeled
QQQ advantage of 0.45 points. The replay gives no reliable reason to
use this estimate for timing. Keep the paper strategy unchanged.
Run python -m analysis.relative_ridge with the local archives.

## Transfer to DBC versus SPY

Run `python -m analysis.dbc_ridge`. Keep all four predictors, penalty,
21-session horizon and cost buffer unchanged. Substitute DBC for QQQ
only in the outcome, allocation and passive comparator. After training
through 2016, update only after a holding period ends. Compare with
the expanding mean of exactly the same available outcomes.

Across 2,426 overlapping forecasts in the April 2017 to December 28,
2026 replay, the model predicted the winner 53.46% of the time versus
55.03% for the expanding mean. Root mean square errors were 5.786 and
5.804 percentage points respectively. The windows share prices and
are not independent trials.

At 10 basis points per fill the median cumulative return gap was
-29.20 percentage points versus holding SPY and +103.25 versus DBC.
Only one of 21 schedules beat SPY. At 30 basis points all schedules
stayed in SPY because the switching buffer increased. The December 28
forecast of -0.786 points for DBC relative to SPY over the next 21
sessions is small compared with historical errors. Keep this model
out of automatic trading.

### When did the prediction change the choice?

Among 2,426 completed forecast dates the ridge model and historical
mean disagreed on 132, all favoring DBC under ridge and SPY under the
mean. Taking the earliest disagreement and skipping the rest of each
21-session hold left 11 periods. Ridge won five and trailed by 0.578
percentage points on average. Across all maximum-size disjoint sets,
it won three to five and the mean gap ranged from -2.652 to +0.628
points. Each isolated comparison charges both funds 10 bp per fill.

For December 28 the historical mean predicted a DBC gap of -0.614
points. Like ridge it favored SPY while the momentum rule chose DBC.
This broader conflict occurred on 455 earlier forecast dates. Taking
the earliest disjoint holds, SPY won 13 of 28 and trailed by 0.183
points on average. Other maximum-size selections allowed eight to 20
wins and mean gaps of -3.343 to +1.671 points. The extrema are computed
separately. Agreement between forecasts trained on the same returns
does not supply independent confirmation. Keep the original paper rule.

## When all three alternatives agree

Run `python -m analysis.dbc_consensus`. Replace a DBC momentum pick
with SPY only when DBC volume balance, the ridge prediction and the
historical mean are all negative. All other picks remain unchanged.
Use prior closes and volumes and trade at the following open.

From the 2017 to December 28, 2026 archive, 86 such signals had
complete 21-session outcomes. Taking the first available date after
each hold gave 12 comparisons. SPY won six and led by 0.292 percentage
points on average after ten basis points per fill on both funds.
Across maximum-size disjoint selections, SPY won three to nine times
and its average gap ranged from -3.271 to +1.304 points.

Full rotation replay across 21 overlapping starting offsets, including
final exits. Cells show median cumulative return differences in
percentage points and counts of schedules with a strictly positive gap.

| Cost per fill | vs momentum | vs volume alone | vs passive SPY |
| --- | ---: | ---: | ---: |
| 10 bp | +4.185 (13/21) | -17.230 (0/21) | -115.986 (0/21) |
| 30 bp | +0.893 (11/21) | -14.220 (0/21) | -154.899 (0/21) |

Across all potential decision dates, including incomplete final holds,
the models removed only 11 of the 113 volume overrides. All 11 fell
between June 24 and July 11, 2022. The comparison with volume alone
therefore depends on a single episode. Do not promote this combined
rule to the paper trial.
