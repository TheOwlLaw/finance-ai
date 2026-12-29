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

## Does coverage hold when the strategy selects DBC?

The same early estimates were applied without refitting. Each row uses
21 sessions from the next open. Below and above refer to the signed DBC
minus SPY gap. The final column counts hits across all maximum-size sets
of nonoverlapping holds, allowing the start dates to vary.

| Prior-close condition | Range | Below | Inside | Above | Disjoint hits |
| --- | --- | ---: | ---: | ---: | ---: |
| DBC selected | Fixed | 81 | 321 | 96 | 11–22 of 29 |
| DBC selected | Volatility | 33 | 426 | 39 | 18–27 of 29 |
| December 29 setup | Fixed | 12 | 56 | 11 | 7–9 of 11 |
| December 29 setup | Volatility | 0 | 77 | 2 | 10–11 of 11 |

The narrower sample requires DBC to lead the 126-session ranking while
falling over 21 sessions as SPY rises. Just 15 of those 79 volatility
half-widths were at or below the registered 6.6448 points. The median was
9.94 points. Across disjoint sets, average fixed minus volatility interval
loss ranged from −4.77 to +8.93. Either method could win depending on
the dates. Do not infer a 77/79 chance of coverage at the current width.

Run python -m analysis.dbc_range_selection to reproduce the conditional
results. This diagnostic leaves both registered forecasts unchanged.

## Direction and point forecasts recorded before the open

Score the December 28 momentum pick of DBC and volume pick of SPY by
direction only. A zero realized gap ties both. For the expanding ridge
and historical mean models in [the replay](relative_ridge.md), multiply
their gross DBC minus SPY predictions by 0.999/1.001 to match the
holding-period score. The resulting predictions are -0.785 and -0.613
percentage points rounded. Compare absolute errors at full precision
with a zero-gap reference using the same verified 21 sessions. These
forecasts share inputs. One result cannot establish repeatable accuracy.
Only momentum sets the initial paper target.
