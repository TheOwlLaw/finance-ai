# Holding chip stocks through the afternoon

Exploratory historical comparison, December 29, 2026. No orders. All numbers are percentage points relative to SPY per scored session, with equal weight for each paired stock within a session. These are fixed times without a news requirement.

Use the first five-minute move starting four minutes after the open. A stock ahead of SPY by more than 0.20 pp qualifies as a leader. A stock behind by more than 0.20 pp qualifies as a laggard. Use four decimal places. Each rule holds SPY for other slots. Enter 54 minutes after the open, then compare selling after 30 minutes with selling ten minutes before the scheduled close. Both exits use the same entry, bid and ask spreads, and 0.10% per stock fill. SPY uses midpoints.

## November 30 through December 28

For NVDA, AMD, AVGO, INTC, MU and QCOM, 112 of 120 stock windows qualified for both exits over 20 sessions. Three potential leaders and three potential laggards were among the eight excluded windows. Requiring both exits can bias the sample.

| Rule | Picks | Short | Late | Late after omitting any one day |
|---|---:|---:|---:|---:|
| Leaders | 41 | -0.0299 | +0.0307 | -0.0186 to +0.1100 |
| Laggards | 44 | -0.0156 | +0.2909 | +0.2428 to +0.3264 |

Of the laggard result, +0.1707 pp came from holding the available chip basket at a constant 40% weight, +0.1178 pp from varying that weight daily, and +0.0024 pp from the individual names chosen. The constant weight is the realized sample average, a retrospective attribution benchmark. The daily weight equals the fraction of measurable names meeting the rule. Its payoff is compared with an equal allocation across all measurable names. Neither comparison is an executable portfolio because quote eligibility depends on later observations.

## Earlier sample check

Apply the identical two rules to August 6 through November 27, with no threshold changes. First check NVDA alone. Then check the six names together, with the laggard rule as primary. Require positive late excess, improvement over the short exit and positive timing contribution before considering a prospective sector timing study. Check whether the result survives dropping any single day. The NVDA observations overlap the six-name sample. This earlier period is a retrospective check, not a forward trial.

### Results

| Earlier sample | Picks | Short | Late | Timing contribution |
|---|---:|---:|---:|---:|
| NVDA laggards | 32 | -0.0990 | -0.1888 | +0.0447 |
| NVDA leaders | 23 | -0.1172 | -0.2000 | -0.0322 |
| Six stocks, laggards | 179 | -0.1022 | -0.0273 | +0.0678 |
| Six stocks, leaders | 160 | -0.1544 | -0.1306 | -0.0314 |

The six-stock laggard rule failed the positive late return requirement. Keep it out of paper trading. The 40% constant allocation contributed -0.1002 pp, timing +0.0678 pp, and stock selection +0.0052 pp. Dropping one session at a time left timing positive (+0.0542 to +0.0797) and the late exit better than the short exit (+0.0504 to +0.0933). The late return itself ranged from -0.0537 to +0.0004 pp.

All 480 signals were available. Of these, 453 had paired prices. The 27 exclusions included 11 laggards and nine leaders. The separately downloaded NVDA and SPY quotes matched at all three times on all 80 days.

With the local price archives, run `python -m analysis.chip_exits` and `python -m analysis.chip_earlier`. The optional `--capture` flag fetches missing exit or six-stock files using the configured SIP feed. Both require the original fixed calendar and control archives.
