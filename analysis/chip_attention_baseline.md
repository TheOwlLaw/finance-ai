# Price-only comparison for the December 29 chip headline

The [frozen call](chip_attention_dec29.json) predicts that the absolute difference between SOXX and SPY open-to-close returns will exceed the preceding 20-session median. Across the archived January 2016 to December 17, 2026 history, 1,358 of 2,714 eligible full sessions cleared that hurdle. Short sessions contribute to the lookback but do not serve as targets. This sample includes days with news. It measures the frequency without conditioning on news.

Does recent relative volatility improve the estimate? Split prior sessions according to whether the five-session median exceeded the 20-session median before that open. Fit the rate within each group using one pseudo-hit and one pseudo-miss. After 252 completed full sessions, score each next session before adding its outcome to the training set. Lower mean squared probability error is better. A constant 50% forecast scores 0.25.

| Scored sessions | Count | Five vs twenty | All prior full sessions |
|---|---:|---:|---:|
| Feb 2017 to 2019 | 725 | 0.250340 | 0.250455 |
| 2020 to 2022 | 752 | 0.250121 | 0.250162 |
| 2023 to Dec 17, 2026 | 985 | 0.250206 | 0.250179 |
| Combined | 2,462 | 0.250220 | 0.250255 |

The December 29 setup falls in the lower or equal group, with 1,380 historical examples and a smoothed estimate of 48.48%. Neither fitted model improved on 50% overall. Retain 50% as the simple comparator. This exploratory study does not estimate the effect of news or predict the direction of a trade.

Reproduce with python -m analysis.chip_attention_baseline using the local price and forecast archives.
