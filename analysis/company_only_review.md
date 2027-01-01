# Did company-only purchase reports add timely information?

Four archived headlines named a company without an explicit ticker by
December 29, 2026 at 06:25 UTC. Three had a unique normalized name in
the local SEC company directory and no matching ticker in the tracked
purchase formats during the preceding seven days or at receipt.

| Receipt date | Company | Result |
| --- | --- | --- |
| December 17 | The Cooper Companies | COO trailed SPY by 0.596 percentage points |
| December 22 | Akamai Technologies | AKAM entry spread exceeded 15 basis points |
| December 22 | Anthropic | No directory match. A related ticker headline arrived simultaneously |
| December 23 | CVS Health | CVS and SPY entry timestamps differed by over five seconds |

This retrospective replay uses one minute after local receipt, never
publication or a reported trade date. The endpoint is five minutes before
the same session closes. Use consolidated asks for entry and bids for exit,
with 10 basis points per side on both instruments. Require positive sizes,
valid prices, quotes at most 15 seconds old, spreads at most 15 basis
points and paired timestamps within five seconds. Both failed comparisons
had usable exit quotes. No replacement entry times were selected.

A name match cannot establish ownership, trade size or the date of a
transaction. A current directory lookup is not a historical security master.
One measurable result cannot establish a predictive advantage. Keep the
review separate from the forward study and all order decisions.

Run `python -m analysis.company_only_review` with the local news archive,
SEC name directory and historical market data access.
