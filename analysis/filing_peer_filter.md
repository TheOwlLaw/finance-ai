# Would a peer ETF warning have helped?

All three peer ETFs trailed SPY over the 21 sessions ending December 18,
2026. XLY lagged by 1.22 percentage points, JETS by 2.39 and IWM by 0.76.
All three also lagged over the following five sessions. That week inspired
this rule and is excluded from the historical comparison.

Hold the ETF only when it beat SPY over the previous 21 sessions.
Otherwise hold SPY. Enter at the next adjusted open, exit at the fifth
close, and charge each alternative 10 basis points per side. Compare
against a fixed mix with the same average ETF weight in each sample.
This retrospective control isolates timing from reduced ETF exposure.

Mean timing benefit in basis points per five-session window, across five
possible starting schedules. Each schedule uses non-overlapping holds.
The schedules overlap one another and are sensitivity checks.

| Peer | 2016 through 2020 | 2021 to before Dec 18, 2026 |
| --- | ---: | ---: |
| XLY | -6.62 to -3.22 | -1.16 to +7.27 |
| JETS | -2.92 to +15.36 | -0.21 to +12.45 |
| IWM | -0.29 to +4.68 | -4.76 to +1.16 |

No peer had a positive timing benefit across every schedule in both
periods. Keep this filter out of paper trading. The study tests ETF
returns across all eligible windows. It cannot establish whether a
particular filing predicts an individual stock's return.

Run `python -m analysis.filing_peer_filter` with the project environment
and Alpaca SIP data access. The first run caches adjusted bars locally.
