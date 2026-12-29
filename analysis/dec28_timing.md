# Would waiting until 10:30 improve entry?

In the five sessions ending December 28, 2026, the ask relative to SPY
fell between 09:35 and 10:30 Eastern in 19 of 25 comparisons. In the
preceding 20 sessions it fell in 59 of 98 synchronized comparisons.
No 10:30 observation passed the existing quote checks in either period.

| Symbol | Median spread at 09:35 (bp) | At 10:30 (bp) | Median relative ask change (bp) | Earlier change (bp) |
| --- | ---: | ---: | ---: | ---: |
| MITT | 99.75 | 23.95 | -55.60 | -125.34 |
| XRN | 155.98 | 101.09 | -55.08 | -3.80 |
| UA | 48.54 | 25.03 | -49.42 | -53.31 |
| UAA | 24.24 | 24.13 | -21.60 | -15.56 |
| UTI | 145.44 | 37.45 | -79.05 | -130.84 |

The first three numeric columns cover December 21 through 28. The last
covers November 20 through December 18. Compare each stock ask divided
by the simultaneous SPY ask at both times. A negative change means a
cheaper relative purchase. Use the latest SIP quote strictly before
each check within 15 seconds. Require positive sizes and at most five
seconds of separation from SPY. The spread ceiling is 15 bp for each leg.

The median stock got cheaper on four of five complete recent days and
12 of 19 complete earlier days. The observations share market moves and
two share classes belong to one issuer. The earlier check was added after
seeing the recent results. Both periods predate the proposed entries.
The noon comparison had only two complete days out of five and no
passing stock quotes. These snapshots cannot establish fills or predict
post-disclosure returns. Keep the existing entry times and limits.

Run python -m analysis.dec28_timing with and without --earlier.

## Midpoint and spread attribution

Compare the 10:30 stock-to-SPY ask ratio with the 09:35 ratio. Repeat
using both midpoints. Attribute the difference between these two changes
to relative spreads, including their interaction with price moves.
Negative values indicate a cheaper later purchase. All figures below
are mean basis points from November 20 through December 28.

| Sample | Observations | Ask change | Midpoint change | Spread contribution |
| --- | ---: | ---: | ---: | ---: |
| Five stock symbols | 123 | -43.55 | -1.90 | -41.65 |
| Equal issuer weights, complete days | 24 | -49.13 | +2.07 | -51.21 |
| DBC, separate comparison | 19 | -25.06 | -24.38 | -0.67 |

For equal issuer weights split one quarter equally between UA and UAA.
The average stock discount largely reflects narrowing spreads. Midpoint
changes are indicative and cannot establish execution prices.

DBC was added after the stock results. Its relative ask declined on 14
of 19 synchronized days. The median change was -26.51 bp and the mean
excluding the largest decline was -16.75 bp. Six days lacked paired
observations, including three in the final week. This is an exploratory
comparison, with no new entry rule. It does not establish an advantage
for the full holding period or for a particular future open.

Run python -m analysis.dec28_attribution with and without --dbc. Output
columns give the ask, midpoint, residual and an alternative that buys
SPY at the earlier ask and sells it at the later bid to fund the purchase.
The second array counts negative observations. The final count shows
how often the ask fell without a corresponding midpoint decline.
