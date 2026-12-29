# Does early relative strength last?

Run python -m analysis.dbc_opening_persistence on the saved adjusted
minute bars. Compare DBC minus SPY returns from the 09:35 to 09:55
Eastern minute opens. Measure later relative returns from 10:30 to
ten minutes before the session close. Skip missing prices and flat
signals. The alternative averages paired 20-minute returns beginning
at 09:31 through 09:35. Require at least three matching offsets with
both funds present at both endpoints.

| Sample | Signal | Scored / possible | Later mean after lead / lag (pp) | Lead minus lag excluding any one period (pp) |
|---|---|---:|---:|---:|
| DBC selected | Exact | 206 / 231 | +0.094 / +0.079 | −0.069 to +0.113 |
| DBC selected | Average | 212 / 231 | +0.073 / +0.134 | −0.088 to −0.019 |
| Quarterly | Exact | 169 / 252 | +0.114 / −0.113 | +0.126 to +0.334 |
| Quarterly | Average | 185 / 252 | +0.150 / −0.064 | +0.153 to +0.307 |

The averaged signal reverses direction between the two samples even
after omitting any single period. These reused observations measure
price changes before trading costs. Missing prints may bias coverage.
The December 29 opening archive lacked the 09:55 DBC bar and enough
paired offsets for the alternative. Neither rule produced a call.
Keep both out of paper execution.
