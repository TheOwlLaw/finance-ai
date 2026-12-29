# Is it worth waiting to buy DBC?

Keep the regular entry window. In the more recent sample a delayed buy obtained fewer shares on average, even though using daily opening and closing prices suggested a small gain.

Run `python -m analysis.peer_entry` with the [rotation archives](peer_cost.md) and historical SIP access. Across 21 possible starting offsets in each period, identify scheduled DBC selections preceded by cash or another fund. Count the first selection for each offset as starting from cash. Restrict the quote comparison to dates with a [weak reading](dbc_peer_move.md) from the prior session.

| Period | Fresh buys | Warnings | Valid pairs | More shares later | Mean change in shares | Median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jul 2016–Dec 2021 | 112 | 13 | 12 | 7 | +0.166% | +0.055% |
| Jan 2022–Dec 28, 2026 | 84 | 14 | 12 | 5 | -0.152% | -0.172% |

Compare the latest DBC ask in the 15 seconds before each cutoff, five minutes after open and ten minutes before close. For equal dollars and identical proportional costs, share change is the early ask divided by the late ask minus one. One earlier pair failed synchronization with SPY and two recent pairs failed spread checks. These exclusions depend on observed quotes, so this is a matched comparison only. Quotes do not guarantee fills.

Using daily open and close instead, the mean share changes on all warning dates were +0.243% and +0.013%. On dates without warnings the corresponding figures were -0.077% and +0.067%. The small samples include clusters of adjacent dates across overlapping schedules. This test measures entry timing only, with no evidence of reliable outperformance against SPY.
