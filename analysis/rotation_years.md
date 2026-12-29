# How much did the strongest year matter?

The momentum strategy finished behind SPY for every tested start offset in the newer history. Its earlier advantage depended heavily on 2008.

| Price history | Contribution removed | Offsets ahead of SPY | Median relative wealth change | Range |
| --- | --- | ---: | ---: | ---: |
| Jan 2007 to Dec 2016 | None | 18/21 | +18.79% | -35.75% to +80.33% |
| Jan 2007 to Dec 2016 | 2008 | 0/21 | -42.32% | -65.14% to -7.05% |
| July 2017 to Dec 28, 2026 | None | 0/21 | -37.78% | -56.17% to -4.33% |
| July 2017 to Dec 28, 2026 | 2022 | 0/21 | -48.85% | -62.28% to -32.55% |

Relative wealth change equals final strategy wealth divided by SPY wealth minus one. For example, the median recent run ended with about 62 cents per dollar of SPY wealth. Both portfolios started with equal capital. These are cumulative ratios.

Run python -m analysis.rotation_years with the archived daily histories. The simulation ranks funds from prior closes, rotates every 21 sessions from each offset, uses opening prices and charges 10 basis points per fill including final liquidation. Cash earns zero. The 21 schedules share most observations. The two histories use separate price sources and warm-up windows.

The omitted year has the highest median log relative return across offsets within each history. Removing its contribution leaves subsequent signals and holdings intact. This hindsight stress test measures concentration. It cannot establish how a strategy could have avoided that year, predict today's DBC trade or reproduce intraday paper fills.
