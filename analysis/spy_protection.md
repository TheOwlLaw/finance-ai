# Waiting for a sustained SPY decline

Run `python -m analysis.spy_protection` on the archived adjusted prices.
After 21 consecutive closes below the trailing 200-session mean including
each close, switch at the next open. Each day outside SPY, choose the
stronger positive 126-session return between IEF and GLD, otherwise hold
cash earning zero. The cash variant skips both funds. Return to SPY at
the next open following a close at or above the mean.

Cumulative returns after 10 basis points per fill including liquidation.
Drawdown is the worst decline from a prior peak using daily valuations.

| Period | Strategy | Return | Drawdown |
| --- | --- | ---: | ---: |
| Dec 19, 2006 through Dec 30, 2016 | SPY | 94.06% | -55.19% |
| | Defensive funds | 97.23% | -32.01% |
| | Cash | 106.35% | -22.91% |
| Nov 15, 2017 through Dec 28, 2026 | SPY | 229.28% | -33.80% |
| | Defensive funds | 94.82% | -34.65% |
| | Cash | 105.66% | -33.80% |

SPY fell 27.99% from the June 20, 2008 exit open to the June 1, 2009
reentry open. It rose in all six other earlier absences and all five
recent ones, including 20.48% from April 3 through May 27, 2020.
At 30 basis points per fill the defensive funds trailed SPY by 23.19
and 143.02 percentage points in the two periods. This rule missed
recoveries and did not reduce recent drawdown. It stays out of the
paper trader. The December 28 reading had zero consecutive closes below
the average and left this research strategy in SPY.
