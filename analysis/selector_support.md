# Does a split vote weaken the QQQ forecast?

For December 29, 2026 the [selector](selector_votes.md) chose QQQ with nine votes, ahead of SPY with seven and momentum with five. Each vote uses a trailing year ending one session apart. These decisions share inputs.

Compare QQQ with SPY from the next open to the 21st close after QQQ wins the vote. Both pay 0.10% per fill. A majority requires 11 votes. The split group includes ties resolved by the most recent vote among leaders. A momentum vote remains separate even if that rule selects QQQ.

| History ending | Vote | Eligible dates | Maximum disjoint periods | QQQ wins | Mean QQQ gap range (pp) |
| --- | --- | ---: | ---: | ---: | ---: |
| 2016 | Split | 26 | 5 | 3 to 4 | +0.603 to +1.161 |
| 2016 | Majority | 1,361 | 67 | 25 to 45 | -0.206 to +0.614 |
| 2026 | Split | 34 | 7 | 3 to 4 | -0.112 to +0.992 |
| 2026 | Majority | 1,277 | 66 | 35 to 48 | -0.012 to +0.744 |

The ranges cover every choice of the maximum number of nonoverlapping periods within each group. Extremes for wins and means may come from different selections. Groups can overlap each other. These are date sensitivity checks, not confidence intervals.

The 23 wins across 34 overlapping recent split starts shrink to three or four wins in seven disjoint periods. Only six recent starts had exactly nine QQQ votes. The sample does not justify overriding the registered forecast or assigning a win probability.

Run python -m analysis.selector_support with the archived histories.
