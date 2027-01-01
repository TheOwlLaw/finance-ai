# Trading costs erase the commodity warning's typical benefit

Keep the [peer warning](dbc_peer_move.md) in research. The prospective test measures direction. A correct forecast can still lose money after switching costs.

Reproduce with `python -m analysis.peer_cost` and the adjusted SIP archives for commodity breadth and rotation. Each period starts independently. For each of 21 starting offsets, select the highest positive 126-session momentum asset every 21 sessions using only previous closes. When DBC is already held and remains selected, act on the prior session's weak reading at the open and restore DBC at the close. Cash requires two extra fills and SPY requires four. Entry and exit dates for the underlying position are excluded.

The table shows median compounded ending wealth differences relative to leaving DBC untouched. Positive values favor switching. Each period covers several years. The percentages are neither annualized nor returns against the S&P 500.

| Period | Temporary holding | No costs | 10 bp per fill | 30 bp per fill | Winning offsets at 10 bp | Median break-even per fill |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Jul 2016–Dec 2021 | Cash | +1.70% | -6.45% | -20.42% | 0/21 | 2.01 bp |
| Jul 2016–Dec 2021 | SPY | +4.00% | -11.45% | -34.69% | 0/21 | 2.36 bp |
| Jan 2022–Dec 28, 2026 | Cash | +6.33% | -0.80% | -14.05% | 5/21 | 8.78 bp |
| Jan 2022–Dec 28, 2026 | SPY | +2.18% | -11.49% | -34.12% | 0/21 | 1.63 bp |

There were 67 and 49 distinct warning dates across schedules, with a median of 40 and 35 actions per schedule respectively. Offsets overlap. The model assumes fractional reinvestment, no intraday cash yield and fills at adjusted opening and closing prices plus costs. The paper trial uses a later entry window and a loss stop, which this comparison omits. The 10 bp cost is a modeling assumption. The same history informed signal exploration.
