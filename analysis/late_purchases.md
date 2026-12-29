# Forward check of late purchase headlines

Research only, separate from automatic paper orders and the six-hour
purchase study. Start at 05:00 UTC on December 29, 2026. The 19 entry
sessions run from December 30 through January 27 on the frozen calendar.

Use the first matching local receipt for each secondary report URL.
Require publication after or at the start and a delay exceeding six hours.
Ignore additional eligible receipts for each ticker for seven days.
Each cutoff is midnight UTC after the preceding trading date. Carry later
receipts into the next interval. Freeze the symbols and source digests at
least 15 minutes before the open. Missed registrations stay missed.

Measure the equal-weight basket from the opening price of minute seven
after the regular open to the daily close using adjusted SIP bars.
Charge stocks ten basis points per side and compare with simultaneous
SPY without costs. Require every price. Retry incomplete measurements.
Report the equal-weight mean of scored days, excluding empty or missing
days. Empty registrations do not prove complete news coverage.

The entry minute was chosen after historical exploration. This test uses
new observations. Related reports may describe the same trade, and news
headlines do not verify ownership or the transaction date.

## Secondary quote comparison

For the same registered baskets, independently retrieve the most recent
SIP quotes strictly before minute seven and five seconds before close.
Apply the [historical quote checks](purchase_quotes.md) and keep rejected
weights in cash. A failed exit or benchmark check leaves the day unmeasured.
Missing minute bars in the primary study do not suppress this comparison.
Recheck the receipt list and replay archived quotes on each read.
Quotes are indicative and this study submits no orders.

## Interpreting empty registrations

On the public official trade monitor, open the late purchase section and
select **Show purchase search coverage by session**. The first possible
eligible receipt falls after 11:00 UTC on December 29, six hours after
the earliest allowed publication. Later intervals run from the preceding
cutoff to the current cutoff, including intervening weekends.

Count only targeted purchase searches started and completed inside the
elapsed interval. Show successful runs, nonempty responses, failures and
the longest time between successes, including the edges. Flag an empty
registration as limited when no successful search returned records or a
gap exceeded one hour. The hour is a diagnostic choice. Searches cannot
establish what publishers indexed or whether an official actually traded.
The original basket, deadline and scores remain unchanged.

## Forward comparison of reported names

Before the first cutoff on December 30 UTC, register a secondary
comparison over the same 19 sessions. Use the exact speaker label
including title from each receipt matching the frozen source digest.
Split equal allocations per label equally among its selected tickers.
Spelling and title variants can split a person. No additional headlines
or later substitutions qualify.

Use identical archived entry and exit quotes, cash for rejected names,
costs and SPY reference for both methods. Average each gap equally over
the same measured sessions, including identical weights. Report how
many sessions actually had unequal ticker counts across labels. With
zero such sessions the methods are indistinguishable. The dashboard
recomputes both scores from verified evidence without changing orders.

## Separate December 29 test of additional headlines

Hypothesis recorded before the open on December 29, 2026. The equal
weight basket BMY CMS EMR FPS JPM KEY META NTRA ROIV SNPS TWLO XEL
will finish ahead of SPY after costs. Use only the first additional
search snapshot at 07 UTC, pinned in analysis/disclosed_outcome.py.
Exclude SEIC and SPCX because the original archive already covered
those tickers, regardless of who was named. All remaining headlines
named one official and were over six hours old. They are secondary
reports and cannot verify trades or transaction dates.

Apply the same quote checks as the forward late purchase comparison
at 14:37 and 20:59:55 UTC. Buy at ask and sell at bid with ten basis
points per side. Compare to SPY midpoints. Hold failed allocations in
cash. No eligible entry, missing benchmark or failed exit means no
score. Start scoring at 21:16 UTC. No orders or changes to the 19
scheduled baskets. One session cannot establish repeatability.

### Secondary sector comparison

Before the open freeze each ticker's most positively correlated sector
fund using 21 daily adjusted returns through December 28 after subtracting
SPY returns from each series. The local history is pinned in
`analysis.disclosed_sectors`. These matches can cross industries.

| Fund | Stocks |
| --- | --- |
| XLB | BMY |
| XLC | META, NTRA |
| XLF | JPM, KEY |
| XLI | EMR, ROIV |
| XLK | FPS, SNPS |
| XLP | CMS |
| XLU | TWLO, XEL |

Keep the same cash weights for failed stock entries. Compare active
positions with fund midpoints at the same times. Report the fund basket
gap versus SPY and subtract it from the original stock gap. The residual
includes stock trading costs. Missing required fund quotes suppress
the secondary estimate only. A positive residual cannot establish a
causal effect from one group of headlines.

### Historical tracking check

Run `python -m analysis.disclosed_tracking` with the frozen local snapshot.
Use all 12 names at equal weights and compare open-to-close adjusted
returns before costs. Recompute matches using only the prior 21 returns
each day. From June 30 through December 28, 2026 the mean absolute
basket error was 0.500 percentage points for SPY and 0.528 for the funds.
The funds were closer on 57 of 126 sessions and had lower mean error in
three of six consecutive 21-session blocks.

Applying the fixed December 29 matches retrospectively to the 126
sessions before their 22-price selection window gave 0.524 points for
SPY and 0.562 for funds. Those matches use later information. Both
checks use today's basket membership and neither estimates trading
profits. Retain SPY as primary. Sector differences are descriptive.

### Before the headlines

Run `python -m analysis.disclosed_baseline` for the 21 sessions ending
December 22, before the earliest publication in the snapshot. Apply
the December 29 quote rules to the same tickers, accounting for early
closes. Of 252 possible entries, 128 passed. The full basket beat SPY
on 5 of 21 days. The mean daily gap was -0.281 percentage points and
the median was -0.341. Cash contributed -0.079 points on average and
the invested allocations contributed the remaining -0.202 points.
Rescaling the invested positions to full weight each day gave a mean
gap of -0.422 points. This last number is a separate diagnostic.

The dashboard counts earlier gaps strictly below the December 29 gap.
The names were selected later and unrelated news may have affected
those days. This is neither a tradable historical forecast nor a test
of causality. The December 29 hypothesis remains outperformance of SPY.

### Explaining the historical shortfall

Run `python -m analysis.disclosed_costs`. Preserve each day's rejected
positions and original weights. First compare stock midpoint returns
and cash separately to their respective shares of SPY. Next replace
midpoints with ask entries and bid exits. Finally apply modeled fees to
the crossed prices. Verify that these four changes sum to each original
score before averaging.

The mean daily contributions in percentage points were -0.0740 from
stocks at midpoints, -0.0789 from cash, -0.0262 from spreads and -0.1014
from modeled fees. Even removing both trading costs left a -0.1529 gap
at unchanged eligibility. Midpoint execution is hypothetical. Apply the
same decomposition to December 29 only if its quote score is valid.
