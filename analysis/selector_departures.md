# What did switching away from QQQ contribute?

The [21-vote selector](selector_votes.md) spent roughly two thirds of the monthly holding blocks in QQQ. Its maximum decline from a previous peak was smaller than both QQQ and SPY across all 21 starting offsets in each archive. Its terminal advantage over QQQ was sensitive to a handful of switches.

| History | Cost per fill | QQQ blocks / total | Stretches away | Winning stretches | Final wealth vs QQQ | Replace best stretch with QQQ |
|---|---:|---:|---:|---:|---:|---:|
| 2008–2016 | 0.10% | 68 / 106 | 6 | 2 | +0.90% | -24.11% |
| 2018–2026 | 0.10% | 64 / 100 | 7 | 3 | +8.11% | -4.41% |
| 2008–2016 | 0.30% | 68 / 106 | 7 | 2 | -2.37% | -22.85% |
| 2018–2026 | 0.30% | 64 / 100 | 7 | 2 | -0.34% | -9.61% |

Columns show separate medians across overlapping starting offsets. A stretch includes all consecutive 21-session blocks outside QQQ, including changes between funds or cash. For each stretch, replay the entire schedule with QQQ substituted only during that stretch, preserving the remaining decisions and recalculating transaction costs. The product of actual-to-substitute wealth ratios reconciles to final wealth relative to passive QQQ. At 0.10% per fill, replacing the most beneficial stretch left zero earlier and nine later offsets ahead of QQQ. This diagnostic uses hindsight and cannot identify the best stretch in advance.

## Risk comparison

At 0.10% per fill, the median reduction in maximum daily closing drawdown was 18.88 percentage points versus QQQ and 20.99 versus SPY in the earlier archive. The corresponding reductions were 6.44 and 5.24 points in the later archive. These compare each portfolio's worst peak-to-trough decline, which can occur on different dates. They do not measure intraday losses or guarantee protection in the next downturn.

The offsets share most observations and the archives have informed prior research. Keep the selector separate from paper execution. Run `python -m analysis.selector_departures` with the local archives.

## Same-date declines

A separate replay measures each portfolio from SPY's local high to its lowest subsequent close before regaining that high. Include declines of at least 10%. Use the latest equal high and the earliest tied low. A partial recovery does not start a second episode. For this check the last holding block runs through the last available close even if fewer than 21 sessions remain.

The table uses the common schedule dates of March 3, 2008 through December 30, 2016 and August 31, 2018 through December 28, 2026. Each archive resets the high at the start of its common history. The gap between archives is excluded. Selector returns are medians across the same 21 start offsets with 0.10% per fill. Portfolios continue through the boundaries without forced liquidation. The last column compares cumulative returns from the original high to the first SPY recovery close.

| SPY high | Low | SPY | QQQ | Selector | SPY recovered | Selector vs SPY at recovery |
|---|---|---:|---:|---:|---|---:|
| 2008-05-19 | 2009-03-09 | -51.48% | -48.01% | -11.15% | 2011-04-26 | +57.48 pp |
| 2011-04-29 | 2011-10-03 | -18.61% | -13.08% | -13.08% | 2012-02-03 | -9.02 pp |
| 2015-07-20 | 2016-02-11 | -13.02% | -14.83% | -14.83% | 2016-04-18 | -1.62 pp |
| 2018-09-20 | 2018-12-24 | -19.33% | -21.95% | -21.95% | 2019-04-12 | +0.94 pp |
| 2020-02-19 | 2020-03-23 | -33.80% | -27.92% | -27.92% | 2020-08-10 | +14.30 pp |
| 2022-01-03 | 2022-10-12 | -24.50% | -34.17% | -15.08% | 2023-12-13 | +3.13 pp |
| 2025-02-19 | 2025-04-08 | -18.76% | -22.77% | -7.79% | 2025-06-26 | +2.36 pp |
| 2026-10-06 | 2026-12-15 | -11.62% | -17.53% | -18.52% | Open at cutoff | Pending |

The selector lost less than SPY in five of eight episodes and less than both benchmarks in three. Its favorable maximum drawdown results do not imply reliable protection. The last low can change as new prices arrive. All episode boundaries are retrospective. No peak, low or recovery date enters the trading rule.

Run `python -m analysis.selector_declines` with the saved daily archives.
