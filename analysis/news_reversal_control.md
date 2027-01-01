# Does buying early laggards beat SPY?

December 29, 2026 | Exploratory historical replay

Keep the paper strategy unchanged. The six-chip result depended on the single best session. The other two samples lost to SPY.

| Universe | Matched sessions | Laggards | Leaders | Laggards excluding best day |
|---|---:|---:|---:|---:|
| NVDA, Aug 6 to Nov 27 | 80/80 | -0.1812 | -0.1512 | -0.1923 |
| Six chips, Nov 30 to Dec 28 | 13/20 | +0.0336 | -0.0617 | -0.0061 |
| COST and LMT, Nov 30 to Dec 28 | 7/20 | -0.1352 | -0.0793 | -0.1609 |

Values are mean daily differences from SPY in percentage points after modeled trading costs. The last two samples overlap. The three panels cover 100 distinct sessions. These are clock controls without a news requirement. The reversal hypothesis followed inspection of the [leader results](news_filter_controls.md).

Each stock has an equal slot. Use the sign of its five-minute lead over SPY, wait 45 more minutes, then measure 30 minutes using the existing quote replay. Unselected slots and missing signals track SPY. If either side lacks a qualifying quote for a selected stock, exclude that day from both averages. This can bias results. Eight chip picks and fifteen COST/LMT picks lacked quotes. Two COST/LMT signals were missing.

Run `python -m analysis.news_reversal_control` with the original local price archives.
