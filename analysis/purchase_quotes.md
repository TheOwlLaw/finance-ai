# Could the reported purchase basket trade at minute seven?

This retrospective check uses the 15 stocks from [the receipt replay](purchase_window.md).
Only six passed entry checks. Seven had spreads above 15 basis points and
two lacked usable quotes. Rejected allocations stayed in cash. All six
positions had eligible exits. A missing exit would invalidate that day's
estimate and suppress the aggregate.

| Simulation | Mean daily gap vs SPY (pp) |
| --- | ---: |
| All names, minute open to close | +0.302 |
| Eligible names plus cash, same prices | -0.447 |
| Eligible names plus cash, quote midpoints | -0.425 |
| Eligible names plus cash, buy at ask and sell at bid | -0.441 |

Holding rejected allocations in cash changed the result by -0.749 points.
Crossing spreads cost another 0.016 points relative to quote midpoints.
Quotes and bars sample different moments. The three dates are too few to
estimate long-run profitability. Keep this signal in research.

Use the last SIP quote strictly before seven minutes after open and five
seconds before the scheduled close, including the shortened December 24
session. Require positive sizes, age up to 15 seconds and timestamps within
five seconds of SPY. Compare with SPY midpoints for quote runs. Apply
10 basis points per side to stocks only. Average days equally. Displayed
quotes cannot establish fills or available fractional execution.

Run python -m analysis.purchase_quotes after the receipt replay with
historical quote access. This leaves the registered forward score unchanged.

## Does one later attempt help?

Run `python -m analysis.purchase_retry` for an exploratory retry at 10 a.m.
Eastern. Only rejected names may enter then. Keep each original weight
and measure SPY from 9:37 a.m. throughout. Apply the same spread, timing,
exit and cost checks as above.

| December 2026 | Extra eligible stocks | Original gap (pp) | With retry (pp) |
| --- | ---: | ---: | ---: |
| 17 | 0 | -1.138 | -1.138 |
| 23 | 3 | +0.369 | +0.509 |
| 24 | 1 | -0.554 | -0.584 |
| Daily mean | | -0.441 | -0.404 |

Eligibility rose from 6 to 10 of 15. All of the net improvement depended
on December 23. The basket still trailed SPY, so the forward test retains
its original entry time.

## Concentration by reported official

Run `python -m analysis.purchase_concentration` against the saved
receipts and quotes. The source timestamps refer to secondary news.
Entry uses local receipt time with a 15-minute buffer. A seven-day
ticker exclusion removed two of 17 reports, including a second report
for AXP naming a different official. This cannot verify unique trades.

On December 23 seven of eight retained tickers named the same official.
Equal weighting within each named official, then across officials and
finally across sessions changed the quote gap from -0.441 to +0.237
percentage points. This raised the weight of ANT from 12.5% to 50%
that day. Omitting its official's allocation left -0.542 points.
Across all five single-official omissions the mean ranged from -0.542
to +1.016 points. One omission removed an entire session. Rejected
allocations stayed in cash throughout and suppressed reports were
never substituted. These three sessions do not support switching weights
or ranking the officials. The forward paper rules remain unchanged.
