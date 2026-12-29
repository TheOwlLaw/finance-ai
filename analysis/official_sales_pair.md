# Comparing reported purchases and sales

Registered December 29 at 09:39 UTC using two saved sets of secondary headlines. The single attributed name with multiple distinct stocks on both sides supplies 12 purchase and 21 sale names after removing one conflicting symbol. Repeated symbols receive only one allocation per basket. The reports are delayed and do not establish transaction dates, beneficial ownership, size or intent.

The hypothesis is that reported purchases subsequently outperform reported sales. Both portfolios are simulated long only. Measure from December 29 at 14:37 UTC through 20:59:55 UTC using delayed SIP quotes, ask on entry, bid on exit and 10 bp per fill. Compare each equal-weight basket to the same SPY midpoint return, then subtract the sale basket result from the purchase basket result. Rejected entries remain in cash. Missing required exits or a basket with no valid entries prevent a paired score.

Run python -m analysis.official_sales_pair --watch with the original private receipts. The one-day study is exploratory and isolated from paper orders. No inference about future profits can be made from one official on one day.
