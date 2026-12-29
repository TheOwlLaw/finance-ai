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
