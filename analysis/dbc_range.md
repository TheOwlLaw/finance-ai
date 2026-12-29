# DBC versus SPY range registered before December 29, 2026

For the December 29 open through the close of session 21, compare two
symmetric ranges for DBC return minus SPY return, in percentage points.

| Estimate | Lower | Upper |
| --- | ---: | ---: |
| Fixed | -6.9631 | +6.9631 |
| Recent volatility | -6.6448 | +6.6448 |

Score both using adjusted open and close prices and 10 basis points per
side on each fund. Use the same calendar even if a paper order is missed.
This is a separate forecast of relative risk. It does not predict direction,
change the trial or model its stops, timing and fills.

The target coverage is 80%. The fixed half-width is the 80th percentile
of absolute historical gaps. The second uses that percentile after dividing
each gap by the sample standard deviation of the previous 21 daily return
differences times the square root of 21. Multiply by the corresponding
scale through December 28. Both percentiles use 2006 to 2016 Yahoo data.

| 2017 to December 21, 2026 SIP replay | Coverage | Mean width | Mean interval score |
| --- | ---: | ---: | ---: |
| Fixed | 82.10% | 13.93 | 20.94 |
| Recent volatility | 83.20% | 15.37 | 20.42 |

Score equals width plus ten times the distance outside the range. Lower
is better. The volatility model improved 16 of 21 start offsets but only
five of ten entry years. The 2,464 overlapping windows include all market
conditions, not just DBC leadership. Historical coverage does not establish
a probability for this specific entry. The panels were used in prior research.

Run python -m analysis.dbc_range with the archived panels to reproduce.
