# How sensitive is the DBC comparison to the start date?

On December 28, 2026 DBC led the 126-session ranking. Its 21-session return was
-1.16% while SPY gained 3.39%. The earlier positive-but-lagging study does
not describe this setup. Here a match requires a DBC lead, a negative DBC
21-session return and a positive SPY return over those same sessions.

| History | Eligible starts | Nonoverlapping holds | First eligible wins | First eligible mean vs SPY | Range of wins | Range of means vs SPY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2007 to 2016 | 28 | 4 | 2 | +11.37 pp | 2 to 3 | +6.28 to +17.61 pp |
| July 2017 to December 21, 2026 | 78 | 6 | 3 | -1.09 pp | 2 to 5 | -4.24 to +9.28 pp |

The first eligible rule takes the earliest possible start after each hold ends.
The ranges consider every way to fit the maximum number of disjoint holds.
They show sensitivity to dates. They are neither confidence intervals nor
tradable results from choosing the best dates in hindsight. The extremes
for wins and means can come from different selections.

Each replay enters at the next open, rotates every 21 sessions using prior
closes, and exits at the close of session 63. Both sides pay 10 basis points
per fill. Daily opens approximate the paper entry window. The replay does
not model intraday stops, rejected orders or actual spreads.

To isolate the opening decision, start in SPY for 21 sessions and then
follow the same rotation. The original strategy's mean advantage over that
alternative ranges from -1.50 to +3.22 points in the earlier panel and
-2.63 to +6.93 in the later panel. Neither panel establishes a dependable
advantage for starting in DBC. Keep the frozen paper comparison unchanged.

Run `python -m analysis.dbc_start_bounds` with the historical panels and
the December 28 cross-market snapshot. This is exploratory analysis selected
after observing the current signal.
