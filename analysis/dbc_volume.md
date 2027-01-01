# Does volume improve the decision to hold DBC?

**Forward call recorded before the December 29, 2026 open**

SPY ahead of DBC through the January 28, 2027 close. Use the signed
[range study gap](dbc_range.md) after the same 10 bp costs on both funds.
A negative DBC minus SPY gap wins. Zero is a tie. Score once regardless
of whether the paper trader fills. The forecast leaves paper orders unchanged.

At each 21-session rebalance, keep the 126-session momentum selection
except when DBC leads and its prior 21-session volume balance is negative.
Then hold SPY instead. Balance is up-day volume minus down-day volume
divided by total volume, with price direction based on adjusted closes.
The equal comparator counts days instead. Flat days contribute zero.
On December 28 the count was -3 and the volume balance was -9.047%.
The forecasts agree and share the same data.

## Historical comparison

Each cell gives the median cumulative percentage point difference for
volume weighting versus the column benchmark, followed by wins and losses
across 21 overlapping start schedules. Other schedules tied. Enter at
the next open, use complete 21-session blocks, charge costs on each fill
and liquidate at the last close. Early Yahoo data begins in 2006 for
warmup. Later SIP data has its own 126-session warmup.

| Period | Cost per fill | vs rotation | vs equal days | vs holding SPY |
| --- | ---: | ---: | ---: | ---: |
| 2007-2016 | 10 bp | +24.29 (19/2) | +5.91 (11/4) | +74.04 (19/2) |
| 2007-2016 | 30 bp | +18.23 (19/2) | +4.16 (11/4) | +33.41 (15/6) |
| 2017-Dec 21 2026 | 10 bp | +14.99 (13/8) | -6.47 (9/12) | -105.29 (0/21) |
| 2017-Dec 21 2026 | 30 bp | +8.98 (12/9) | -6.07 (9/12) | -143.41 (0/21) |

These previously studied panels do not establish an independent advantage
for volume over counting days. The large cumulative differences span years.
They do not estimate the size of the December 29 forecast.

Run python -m analysis.dbc_volume with the local archives to reproduce.

## How did the specific December 29 disagreement perform?

When DBC led momentum but both day count and signed volume favored SPY,
take the earliest eligible entry and skip starts through the 21st close.
Measure SPY minus DBC in percentage points with identical 10 bp costs
per side. Keep dates fixed when removing the largest SPY advantage.

| Period | Starts | Disjoint SPY wins | Mean | Median | Mean without best |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2007-2016 | 43 | 2 of 9 | -1.231 | -3.925 | -3.433 |
| 2017-Dec 21 2026 | 52 | 5 of 10 | -0.784 | +0.165 | -1.839 |

Across all maximum-size disjoint selections, earlier mean gaps ranged
from -4.091 to +1.180 points and recent gaps from -2.820 to +1.123.
The choice of start dates can change the sign. Even on the recent dates
when only volume favored SPY, the mean gap ranged from -5.012 to -0.627
across eight disjoint holds. The earlier six such holds gave +0.471 to
+5.106. This instability argues against promoting the override.

Run python -m analysis.dbc_volume_cases to reproduce the four vote
combinations. Groups can overlap in time. They are not independent trials.
This diagnostic follows registration and does not change the forecast.

## Did December distributions change the selection?

The December 28 snapshot was checked against raw SIP closes and cash
distributions reported by the same broker. The cash column accrues ordinary
dividends per share without reinvestment for ex-dates strictly after the
starting close through the final close. This is a retrospective reconciliation.

| Fund and horizon | Price only | Price plus cash | Adjusted closes |
| --- | ---: | ---: | ---: |
| DBC, 21 sessions | -4.10% | -1.15% | -1.16% |
| SPY, 21 sessions | +3.05% | +3.38% | +3.39% |
| DBC, 126 sessions | +5.69% | +8.94% | +8.93% |
| SPY, 126 sessions | -0.33% | +0.24% | +0.25% |

DBC ranked first among eight funds on all three 126-session measures.
SPY changed sign, so using raw prices could change a trend filter.
The signed DBC volume balance moved from -14.75% raw to -9.05% adjusted.
The competing SPY forecast was unchanged. Neither December distribution
is earned on a December 29 entry, even if cash arrives later.

Run python -m analysis.dbc_distributions with the archived cross-market
snapshot and SIP access. The numbers concern the signal lookback only.
