# December 29 news timing sensitivity

The strict paired news test retains four complete comparisons. Missing COST and LMT trades were outside the two price endpoints needed for the five-minute signal. This separate retrospective check uses the trader receipt minute and makes no substitutions for missing prices.

Compare stock and SPY minute opens at offsets zero and five. Choose the stock only if it led SPY, otherwise choose SPY. Allow 17 more minutes for delayed delivery and processing, then compare ask to bid over 30 minutes, charging each side 10 basis points per fill. Historical bars approximate availability. This was specified after the trading day.

| Ticker | First five minutes vs SPY (pp) | Stock minus SPY after costs (pp) | Rule pick |
| --- | ---: | ---: | --- |
| AAPL | +0.042 | +0.188 | AAPL |
| COST | +0.055 | -0.150 | COST |
| LMT | +0.049 | +0.054 | LMT |
| NVDA | -0.380 | +0.558 | SPY |
| PEP | +0.072 | -0.016 | PEP |
| WMT | +0.050 | -0.103 | WMT |

All six paired quotes passed. The five stocks selected all lost money, with two ahead of matched SPY. Including the SPY selection at zero relative return, the mean gap was about -0.005 percentage points. The biggest subsequent winner was skipped. Overlapping observations from one day cannot establish a predictive advantage. Keep the paper rules unchanged.

Run `python -m analysis.paired_endpoint_replay` with the local December 29 partial archive and SIP credentials.
