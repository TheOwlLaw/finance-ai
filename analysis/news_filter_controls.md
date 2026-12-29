# Does a stronger five-minute lead help?

December 29, 2026

The stricter rule reduced losses but did not beat SPY in either chip sample. Keep it in research. The primary paper portfolio is unchanged.

| Historical control | Scored / total | Stock picks before / after | Original vs SPY | Filtered vs SPY |
|---|---:|---:|---:|---:|
| NVDA, Aug 6 to Nov 27 | 80 / 80 | 33 / 23 | -0.1512 pp | -0.1172 pp |
| Six chip stocks, Nov 30 to Dec 28 | 112 / 120 | 56 / 41 | -0.0490 pp | -0.0299 pp |
| COST and LMT, Nov 30 to Dec 28 | 23 / 40 | 7 / 0 | -0.0648 pp | 0.0000 pp |

The original rule buys a stock on any positive five-minute lead over SPY. The filter requires a displayed lead above 0.20 percentage points. Otherwise each rule holds SPY. Signals start 4 minutes after the open for chips and 94 minutes after the open for COST and LMT. The 30-minute measurement begins 50 minutes after signal observation starts. Stock returns cross the spread and pay 10 basis points per fill. SPY uses midpoints. Calls have equal weight within each scored day, then days have equal weight. These gaps are per window, not compounded returns.

Removing any one day left the filtered chip results negative in both samples. For the six chip stocks, keeping the strongest qualifying picks added 0.0072 pp per scored day over randomly retaining the same daily count of original picks. Only seven days could distinguish selection from trading less. Three qualifying chip calls lacked paired quotes. COST and LMT had two incomplete signals and fifteen unpaired windows. Missing observations can bias results.

These are fixed-clock historical controls without a news requirement. They do not establish the value of the news signal. The separate 20-session forward study starts December 30. Reproduce locally with the archived prices and `python -m analysis.news_filter_controls`.
