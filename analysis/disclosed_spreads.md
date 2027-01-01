# Does a tighter opening spread help?

For the 12 tickers from the December 29 political purchase snapshot,
reapply the original liquidity checks at 09:37 Eastern each session.
Rank eligible stocks by proportional spread, breaking ties alphabetically.
Drop the middle stock on odd counts. Compare equally weighted halves
without cash. Require both groups to have complete exit quotes.
The benchmark uses SPY midpoints. Each stock crosses the spread and
pays 0.10% per fill. Gross results use midpoints without fees.

Across all 21 prior sessions from November 23 through December 22,
the narrow half averaged −0.441 percentage points versus SPY and the
wide half −0.435. Narrow minus wide averaged −0.027 points gross and
−0.006 net. The net median was −0.084 points, with 9 wins. Removing
any one session gave means ranging from −0.161 to +0.101 points.

The lower trading cost did not reliably improve returns. The universe
was selected later, so these are retrospective comparisons of the same
stocks, not returns from trading disclosures known on those dates.

The December 29 exploratory comparison was specified after the open.
Use the archived opening snapshot for membership and prices even if
quotes are revised later. XEL, BMY, KEY and META form the narrow half.
JPM, FPS, CMS and EMR form the wide half. Run
python -m analysis.disclosed_spreads after the closing replay to see
the separate outcome. The original basket and paper trial are unchanged.
