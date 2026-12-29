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
