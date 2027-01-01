# Reported official purchases during the paper entry window

Exploratory replay of 17 purchase headlines received December 16 to 23,
2026 UTC. These secondary reports arrived over six hours after publication
and fall outside the registered study. After seven-day ticker deduplication
the sample contains 15 stocks across three sessions. Use the first open
at least 15 minutes after local receipt. Never assume access on trade date.

Equal-weight stocks within each day and days within the sample. Compare
adjusted minute opens to daily closes against concurrent SPY, charging
10 basis points each way to stocks only. Four stocks lack some minute
bars. Of ten offsets tested, only three have prices for all names and SPY
across every day. Freeze those offsets before removing any stock.

| Minutes after open | Mean gap vs SPY in percentage points |
| --- | ---: |
| 0 (daily open reference) | +0.224 |
| 7 | +0.302 |
| 9 | +0.275 |
| 11 | +0.297 |

Averaging the three complete offsets gives +0.228 on December 17,
+1.313 on December 23 and -0.667 on December 24. The overall mean
of +0.291 stays positive when dropping any one stock, but falls to
-0.220 without December 23. The offsets reuse the same trading days.
Minute opens are hypothetical and do not guarantee execution.

Keep this rule out of trading. Three dates cannot establish an advantage.
Run python -m analysis.purchase_delay followed by python -m analysis.purchase_window
with the local research ledger and historical market data access.

## How much did repeated coverage change the result?

Use the same three sessions, cost model and fixed minute offsets 7, 9 and
11. Within each session, give equal weight to each retained observation.
Then weight the three sessions equally.

| Retention rule | Observations | Mean excess vs SPY (pp) |
| --- | ---: | ---: |
| Every headline | 17 | +0.390 |
| Once per ticker per session | 16 | +0.357 |
| Once per ticker per seven days | 15 | +0.291 |

The first reduction removes a second PANW headline received at the same
time with a different rendering of the reported buyer's name. The second
removes AXP from December 24 after its December 23 inclusion, although
the reports named different representatives. Neither comparison proves
whether two reports refer to a single transaction. Counting every headline
raised the mean by 0.099 points in this sample. The original study already
applies the seven-day filter and its score remains unchanged.

Run `python -m analysis.purchase_repeats` after the window replay. Missing
supplemental minute bars are requested separately. A missing price at any
fixed offset prevents the comparison.

## How much of the gap tracked sector funds?

Match each stock with the sector ETF whose daily returns relative to SPY
had the highest positive correlation with the stock's own relative returns
over the preceding 21 sessions. Exclude the entry session. The fund list
is XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV and XLY.
These are statistical comparisons, not industry classifications.

| Session | Stocks vs SPY (pp) | Matched funds vs SPY (pp) | Stocks vs matched funds (pp) |
| --- | ---: | ---: | ---: |
| December 17 | +0.228 | +0.016 | +0.212 |
| December 23 | +1.313 | +0.243 | +1.070 |
| December 24 | -0.667 | +0.043 | -0.710 |
| Equal-day mean | +0.291 | +0.101 | +0.191 |

Columns round independently. Match one fund per stock, preserving repeat
fund weights. Compare the same minute offsets 7, 9 and 11 with each
session's close. Only stocks incur the original 10 basis points per side.
Funds and SPY are uncharged benchmarks. Use SPY for unmatched stocks.

With 63 prior sessions, the mean stock gap over the funds is +0.192
points. ANT has insufficient history at that horizon and uses SPY.
Without December 23, the mean stock gap is -0.249 points at 21 sessions
and -0.253 at 63. The remainder can reflect different market exposures,
noise and other news. It does not identify an effect of political trades.

Run `python -m analysis.purchase_sectors` after the window replay.

## Prospective sector comparison

For the 19 planned sessions from December 30, 2026 to January 27, 2027,
use only late purchase baskets whose recorded receipts reproduce. Before
each open, save a separate comparison fund per stock using the 21-session
method above. Keep the 22 prior daily closes and freeze the choices. Skip
the comparison if registration misses the open. Missing prices can be
retried after registration without changing the chosen funds.

Use the original seventh-minute entry and same-day close for the stocks,
SPY and funds. The primary diagnostic is the equal-day mean of stock
excess over SPY minus matched fund excess over SPY. Preserve original
stock costs and report each fallback to SPY. No forecast, no-match or
unverified days cannot contribute a zero return. Compare results only on
paired days. This diagnostic cannot create or alter a paper order.

The public official trade monitor shows the choices and results. Run
`python -m analysis.late_purchase_sectors --watch` for a separate local
monitor if the main forecast worker predates this update. The monitor
checks every five minutes while awake through the February 4 UTC cutoff.
