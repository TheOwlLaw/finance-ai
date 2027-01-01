# Does overnight commodity strength persist?

The pattern weakened outside the selected DBC periods. Keep it out of
paper execution. Results are exploratory and use adjusted minute prints.

| Sample | Positive / negative signals | Mean DBC minus SPY after positive signal | After negative signal | Mean strategy gap vs holding SPY per block at 10 bp per fill |
| --- | ---: | ---: | ---: | ---: |
| 11 previously selected DBC periods | 101 / 105 | +0.243 pp | -0.087 pp | -1.466 pp |
| First 21 sessions of each quarter in 2023–2025 | 89 / 106 | -0.031 pp | +0.126 pp | -2.535 pp |

Each block reserves day one for the prior price. Compare the open of the
last regular minute with the next opening minute for DBC and SPY. This
overnight proxy includes one minute of the prior session. A positive
signal means DBC gained more than SPY or fell less. Measure returns from
09:51 Eastern to ten minutes before close. Allow up to four minutes for
a common exit print. This fallback was added after identifying missing
exits. Missing signal or entry prices leave the strategy in cash.

The two signal columns use gross intraday moves. The strategy buys DBC
only after a positive signal and exits daily. The passive comparator buys
SPY once at 09:51 on day two and sells ten minutes before the last close.
At zero fees the mean strategy gap was +0.180 pp in selected periods and
-1.269 pp in the separate periods. At 10 bp per side, the strategy won
5 of 11 and 4 of 12 blocks respectively. Prints are proxies, with no
guarantee of executable prices or timely data delivery.

Run python -m analysis.dbc_overnight after populating the dbc_daytime
archive. Additional quarterly bars are cached locally.
