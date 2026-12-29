# DBC entry timing over three years

Keep the original paper entry window. The recent advantage of waiting
until 10:30 Eastern did not persist in earlier data.

Compare DBC divided by SPY at 10:30 with the same ratio at 09:35.
Use the opening trade of each adjusted five-minute SIP bar. Negative
changes mean waiting made DBC cheaper relative to SPY. These trades
may occur at different seconds and cannot establish executable prices.

| Period | Usable sessions | Cheaper later | Mean change (bp) | Median (bp) |
| --- | ---: | ---: | ---: | ---: |
| 2024 | 251 of 252 | 129 | -2.27 | -1.30 |
| 2025 | 249 of 250 | 124 | -3.01 | +0.28 |
| 2026 through November 19 | 223 of 223 | 105 | +1.01 | +2.64 |
| Earlier sample | 723 of 725 | 358 | -1.51 | +0.47 |
| November 20 to December 28, 2026 | 25 of 25 | 15 | -16.38 | -4.26 |

The last 25 sessions motivated the question. On all 19 days with
synchronized quotes, the sign matched the [ask comparison](dec28_timing.md).
The mean absolute difference was 4.13 bp. For the six remaining days
the trade proxy favored waiting once and averaged +8.32 bp. Dropping
those dates made the recent pattern look stronger. The missing quotes
remain missing and no trade prices replace them in the quote study.

Run python -m analysis.dbc_earlier with Alpaca SIP access. The optional
overlap check uses the local archives from analysis.dec28_attribution
with --dbc. No trading rule or active study changes.
