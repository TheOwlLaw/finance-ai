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
