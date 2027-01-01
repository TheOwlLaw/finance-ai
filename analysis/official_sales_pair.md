# Comparing reported purchases and sales

Registered December 29 at 09:39 UTC using two saved sets of secondary headlines. The single attributed name with multiple distinct stocks on both sides supplies 12 purchase and 21 sale names after removing one conflicting symbol. Repeated symbols receive only one allocation per basket. The reports are delayed and do not establish transaction dates, beneficial ownership, size or intent.

The hypothesis is that reported purchases subsequently outperform reported sales. Both portfolios are simulated long only. Measure from December 29 at 14:37 UTC through 20:59:55 UTC using delayed SIP quotes, ask on entry, bid on exit and 10 bp per fill. Compare each equal-weight basket to the same SPY midpoint return, then subtract the sale basket result from the purchase basket result. Rejected entries remain in cash. Missing required exits or a basket with no valid entries prevent a paired score.

Run python -m analysis.official_sales_pair --watch with the original private receipts. The one-day study is exploratory and isolated from paper orders. No inference about future profits can be made from one official on one day.

## Pre-publication reference

Replayed the same baskets from November 23 through December 22, before the earliest December 23 publication in either snapshot. Use the same session-relative timing, including early closes. Of 21 sessions, November 27 and December 10 lacked valid sale basket outcomes. On the 19 paired dates, the purchase group won six times and averaged -0.315 percentage points versus SPY. The sale group averaged -0.136 points versus SPY. The mean paired gap was -0.179 points and the median was -0.184.

These symbols were chosen after this historical period. The reference describes pre-existing differences and cannot establish a predictive edge. Run python -m analysis.official_sales_prior with the saved receipts and SIP access. The dashboard reads saved measurements only.

## Cost breakdown

On the same 19 dates, purchase minus sale contributions averaged -0.1632 percentage points from stock moves versus SPY and +0.0116 from uninvested cash versus SPY. Crossing spreads contributed -0.0018 points and modeled fees -0.0257 points. Even with midpoint execution and no fees the gap was -0.1516 points. The different share of allocations passing entry checks affects each contribution. Run python -m analysis.official_sales_costs to reconcile each measured date and the forward result when available.
