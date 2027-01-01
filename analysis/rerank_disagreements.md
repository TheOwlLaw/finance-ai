# How much depends on the best rotation?

Keep the [filtered ranking](leader_rerank.md) experimental. In 2023 through December 28, 2026 the median schedule picked a different fund on ten rotations. The median number of winning disagreements was five. The strongest interval favored DBC over EEM in 11 schedules and GLD over QQQ in ten. Schedules overlap heavily.

Figures show median percentage change in ending wealth relative to original momentum, with the number of positive schedules out of 21 in parentheses. This uses a wealth ratio, distinct from the percentage point return gaps in the earlier study. SPY is a separate benchmark in that study.

| Sample | Basis points per fill | Full | Without best interval | Without worst interval |
|---|---:|---:|---:|---:|
| 2006–16 | 10 | -10.95 (9) | -19.94 (6) | +8.41 (12) |
| 2006–16 | 30 | -10.95 (9) | -20.26 (6) | +8.41 (12) |
| 2017–22 | 10 | +41.01 (19) | +19.54 (17) | +54.74 (20) |
| 2017–22 | 30 | +43.85 (19) | +21.96 (17) | +58.69 (20) |
| 2023–26 | 10 | +3.81 (14) | -7.69 (7) | +12.54 (18) |
| 2023–26 | 30 | +5.90 (14) | -7.61 (8) | +13.00 (18) |

Each 21-session interval starts at the open and ends just before the next rebalance, with final liquidation at the last close. Charge turnover to the interval that starts with the trade. Check compounded results against both original portfolio replays. Set the largest positive or largest negative log wealth difference per schedule to zero while retaining all other contributions. This retrospective sensitivity test cannot identify winning trades in advance.

Run python -m analysis.rerank_disagreements using the same local histories.
