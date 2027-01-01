# Does overseas weakness help time a move out of SPY?

The candidate holds SPY unless SPY, EFA and EEM all have nonpositive
126-session returns. Then it holds the strongest positive asset in the
paper universe or cash if none qualifies. Domestic timing requires only
SPY weakness. Rotation always picks the leader or cash.

Use prior closes, next-open trades, 21-session holds and final close
liquidation. Each start offset keeps only complete holds. The table gives
median cumulative return differences in percentage points across 21
overlapping schedules. Parentheses count schedules the candidate won.
These are exploratory comparisons on previously studied data.

| History | Cost per side | vs hold SPY | vs domestic timing | vs rotation |
| --- | ---: | ---: | ---: | ---: |
| 2007-2016 | 10 bp | -0.48 (10) | -21.88 (2) | -29.48 (5) |
| 2007-2016 | 30 bp | -13.08 (9) | -14.85 (4) | -8.83 (8) |
| 2017-2026 | 10 bp | -108.80 (0) | +45.25 (20) | +27.13 (13) |
| 2017-2026 | 30 bp | -116.98 (0) | +46.34 (21) | +42.22 (14) |

The early Yahoo panel uses 2006 for warmup. The later SIP panel starts
January 2017 with its own warmup and ends December 21, 2026. At 10 bp
the median reduction in maximum drawdown against holding SPY fell from
23.60 points to zero between periods.

On December 28, SPY was up 0.247% over 126 sessions while EFA and EEM
were down 2.529% and 14.632%. Both timing rules chose SPY. The paper rule
chose DBC (+8.925%). The international filter failed the recent passive
benchmark on every schedule. Keep the existing paper comparison unchanged.

Run python -m analysis.international_confirmation with the local historical
panels and December 28 cross-market archive. Output columns give cost,
benchmark, wins, median return gap and median drawdown improvement.
