# Did opening timing explain the December 24 forecast misses?

Both research calls trailed SPY on December 24, 2026. Moving entry into
the paper trader's usual window left FXI behind at every sampled minute.
The analyst basket was more sensitive to timing.

| Forecast | Registered open (pp) | Mean over entry minutes (pp) | Range (pp) | Positive minutes |
| --- | ---: | ---: | ---: | ---: |
| FXI | -0.401 | -0.395 | -0.498 to -0.305 | 0 of 10 |
| COST, DIS and WMT | -0.263 | -0.035 | -0.146 to +0.081 | 3 of 10 |

All numbers are percentage points relative to SPY after the original
scoring adjustments. FXI must clear a 0.10-point hurdle. The analyst
basket uses equal initial weights and 10 basis points per side on the
stocks, with an uncharged SPY benchmark.

The diagnostic replaces each opening price, including SPY's, with the
opening trade of the same minute from 9:35 through 9:44 a.m. Eastern.
The close stays fixed. Only 9:42 through 9:44 were positive for the
basket. Those times were identified after seeing the results. Neither
the ten overlapping comparisons nor the two forecasts on one date
provide independent evidence for a preferred entry time.

Keep the original scores and the follow-up study unchanged. Minute
prices are proxies and do not establish tradeable quotes or broker fills.
The two follow-up sessions through December 29 had no qualifying basket.

Run `python -m analysis.dec24_entry` from the project root with the
archived forecasts and consolidated data access. The replay verifies
the original outcomes, matches daily opens and closes, and requires
complete synchronized minute bars. It uses a separate local cache.

## Forward timing comparison

Before the December 30 registration cutoff, fix the comparison for the
remaining 19 sessions through January 27, 2027. Use only scored baskets
from the original late analyst study. No trade changes or extra forecasts.

The primary measure is the equal-day average of the ten-minute mean gap
minus the registered open gap, in percentage points. Report both levels
against SPY. Use the same prices, offsets and cost conventions described
above for each day's own basket and close. Each qualifying session
contributes once. No-match and missed sessions carry no return. Incomplete
minute sets are retried and excluded until verified. Never select the
best minute. A positive change alone does not imply a gain against SPY.

Run `python -m analysis.late_target_timing` for one check. The local
forecast monitor also checks on its next startup. The dashboard reads
the separate timing archive without making market data requests.
