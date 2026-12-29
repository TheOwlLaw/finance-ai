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
