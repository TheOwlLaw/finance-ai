# Did the selector add value by timing its switches?

The [single-choice selector](selector_votes.md) beat most alternative timings with the same fund exposure. Its advantage over using the previous decision was concentrated in the later archive. These tests compare timing methods. A positive number here does not establish outperformance of SPY or QQQ.

| Input archive | Cost per fill | vs shifted holdings | vs shifted rules | vs prior decision | vs prior decision without best year |
|---|---:|---:|---:|---:|---:|
| 2006 to 2016 | 0.10% | +64.16% | +27.68% | -4.30% | -7.68% |
| 2006 to 2016 | 0.30% | +73.57% | +36.26% | +0.03% | -7.09% |
| 2017 to Dec 28, 2026 | 0.10% | +51.14% | +45.70% | +50.27% | +23.71% |
| 2017 to Dec 28, 2026 | 0.30% | +44.81% | +46.28% | +51.48% | +23.51% |

Numbers are median cumulative relative wealth differences across 21 overlapping starting schedules. Each archive warms up independently. Each cost setting applies to both historical rule selection and subsequent fills.

- **Shifted holdings.** Rotate the actual sequence of 21-session holdings by every nonzero block offset. Exclude identical sequences and those changing the number of buys and sells, including cash transitions and final liquidation. At 10 bps the median schedule had 15 eligible shifts in the earlier archive and 76 in the later one.
- **Shifted rules.** Rotate the SPY, QQQ and momentum decisions. Whenever the shifted rule picks momentum, use that date's available momentum leader. Compare actual wealth to median shifted wealth within each schedule. Both circular comparisons reuse future decisions and serve only as historical diagnostics.
- **Prior decision.** Restart both portfolios on the second block. Compare current rule selection against the rule selected one block earlier. Both use the same contemporaneous momentum leader when applicable. The current rule beat the delayed one in 4 of 21 earlier schedules and all 21 later schedules at 10 bps. Excluding each schedule's strongest calendar year of log relative performance left zero and 21 wins respectively. Later decisions are unchanged.

The earlier reversal and repeated testing on overlapping price histories limit confidence. Keep the existing prospective study unchanged. Reproduce with python -m analysis.selector_timing_controls using the archived panels.
