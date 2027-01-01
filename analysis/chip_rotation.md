# Can chip export headlines improve a sector rotation?

This secondary prediction uses the same 20 scheduled sessions as the [volatility experiment](chip_daily.md). Freeze both fund selections in the premarket record before observing any session returns.

1. Compare SOXX and SPY adjusted growth from the first open to the last close of the previous 20 sessions. The trend rule selects the higher growth factor, with ties going to SPY.
2. The news rule holds SPY when the search has a fresh qualifying headline. Otherwise it follows the trend rule.
3. Compare both against holding SPY for the same intraday window. The hypothesis is that the news rule beats both after costs. Count switches because zero changes imply no information about the value of news.

For all three, simulate buying at the prevailing ask at 9:35 am Eastern and selling at the bid five seconds before the close. Require consolidated quotes strictly before each boundary, at most 15 seconds old, spreads at most 15 basis points and timestamps within five seconds across funds. Charge 10 basis points per fill in addition to crossing the spread. Compound only common measured sessions. Display failed quote checks separately. Search failures and missed registrations remain visible in the companion study.

These are hypothetical intraday returns on fully allocated capital. They omit overnight exposure and assume execution at displayed prices. They do not represent the broker paper account or a buy-and-hold S&P 500 benchmark. No orders are submitted. One short sample cannot establish persistent outperformance.
