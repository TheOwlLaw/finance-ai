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

## Does buying laggards solve the problem?

No tested rule beat SPY after the modeled charges. The reversal test buys only stocks trailing SPY by more than 0.20 percentage points over the same five minutes. All other allocations stay in SPY. This exploratory comparison uses the same measured calls and daily weights as above.

| Sample and rule | Stock picks | Midpoint gap | After spread | After spread and fees |
|---|---:|---:|---:|---:|
| NVDA leaders | 23 | -0.0567 | -0.0599 | -0.1172 |
| NVDA laggards | 32 | -0.0143 | -0.0191 | -0.0990 |
| Six chip stocks, leaders | 41 | +0.0574 | +0.0425 | -0.0299 |
| Six chip stocks, laggards | 44 | +0.0806 | +0.0645 | -0.0156 |
| COST and LMT leaders | 0 | 0 | 0 | 0 |
| COST and LMT laggards | 3 | +0.0187 | +0.0125 | -0.0169 |

Gaps are in percentage points versus SPY. For the six chip stocks, both signals had positive returns relative to SPY after crossing the spread. The assumed 0.10% charge per fill erased that advantage. Earlier NVDA results were already negative at midpoint prices.

A second comparison holds the daily number of stock picks fixed and draws from **all** measured chip stocks that day, including those with negative signals. Against that expected return, leaders added 0.0046 pp per day and laggards lost 0.0059 pp per day. Only 15 of 20 days could distinguish each rule from random selection. The laggard rule beat SPY after costs on five days, lost on eleven and tied on four. The higher gross return does not support switching the paper strategy.

Reproduce with the archived quotes and `python -m analysis.news_cost_attribution`.

## Can one delayed quote check reduce exclusions?

A separate historical replay checks each failed entry or exit once more, exactly 15 seconds later. Valid quotes stay fixed. The exit remains scheduled at the original time even if entry is delayed. The stock and SPY move together to the retry time. All spread and synchronization limits still apply. An invalid retry at entry prevents any exit check. An invalid exit leaves the outcome unknown.

| Sample | Complete signals | Original scores | Additional scores | Still unavailable |
|---|---:|---:|---:|---:|
| NVDA | 80 | 80 | 0 | 0 |
| Six chip stocks | 120 | 112 | 6 | 2 |
| COST and LMT | 38 | 23 | 6 | 9 |

The replay reproduced all 215 original scores exactly. Coverage rose from 90.3% to 95.4% of complete signals. Two other opportunities lacked full minute data. Six additional windows had positive initial signals. One beat SPY after costs. Those six averaged -0.3046 pp relative to SPY per call. Missing windows can affect the measured result and the direction of that bias remains uncertain. Nine missing exits remain a particular limitation because an actual position would still need to be closed.

This is a retrospective coverage check only. It leaves the December 29 COST exclusion, forward study and paper execution rules unchanged. Run `python -m analysis.news_retry` with local archives. Add `--capture` to collect missing retry quotes from the configured SIP feed.
