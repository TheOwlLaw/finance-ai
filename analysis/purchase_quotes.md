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
