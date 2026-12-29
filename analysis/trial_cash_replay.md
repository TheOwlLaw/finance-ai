# Does dividend accounting change the 63-session comparison?

The trial's cash accrual calculation agreed with a separate per-share
calculation on all 65 overlapping windows from the 127 sessions ending
December 28, 2026. No winner changed. The largest shift was 2.391
percentage points toward DBC.

| DBC minus SPY, percentage points | Price | Cash accrued | Vendor adjusted |
| --- | ---: | ---: | ---: |
| June 29 to September 25 | +17.811 | +17.555 | +17.544 |
| September 29 to December 28 | -8.761 | -6.370 | -6.402 |

Each window holds $100 of each fund from the first open through the last
close without rebalancing or costs. Cash stays uninvested. The check
includes ex-dates after entry through the final day. The largest absolute
gap between cash and vendor-adjusted results was 0.043 percentage points.

These windows share most of their prices. They check accounting only.
They do not test the strategy's selection rule or predict its performance.
The simulated broker balance receives no extra cash.

Run python -m analysis.dbc_distributions to prepare the raw bar cache
with the December 28 research snapshot, then python -m analysis.trial_cash_replay.
