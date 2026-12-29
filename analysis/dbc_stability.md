# Does one day decide the DBC signal?

On December 28, 2026, DBC led SPY by 8.68 percentage points over the
126-session lookback. Neutralizing November 5 reduced that lead to 3.41
points, the smallest lead across all 126 checks. DBC stayed first.

For each date, divide every asset's cumulative growth factor by its own
one-day growth factor on that date. Compare DBC with the highest remaining
return including cash at zero. Treat a tie within 1e-10 percentage points
as loss of the outright lead.

For the historical comparison take the first DBC signal eligible after
the prior hold ends, enter at the next open and exit 21 sessions later
at the open. Separate the resulting nonoverlapping holds by stability.
SPY pays 10 basis points per side. Means are excess percentage points.

| Entry years | Kept lead in every check | Wins at equal costs | Mean at 10 bp | Mean at 30 bp for DBC | Equal-cost mean omitting one entry year |
| --- | --- | ---: | ---: | ---: | ---: |
| 2007 to 2016 | Yes | 5/8 | +0.79 | +0.39 | -1.02 to +1.87 |
| 2007 to 2016 | No | 6/9 | +1.06 | +0.65 | -0.04 to +2.64 |
| 2017 to 2026 | Yes | 8/15 | +0.71 | +0.31 | -1.65 to +1.82 |
| 2017 to 2026 | No | 7/14 | +1.24 | +0.83 | -0.46 to +2.52 |

The two periods use separate historical sources and the later panel ends
December 21. Removing a single entry year can reverse the mean in every
group. Stability describes the current ranking but adds little evidence
of future excess return. Keep it out of the paper selection rule.

Run python -m analysis.dbc_stability with the archived December 28
cross-market snapshot and the existing historical panels.
