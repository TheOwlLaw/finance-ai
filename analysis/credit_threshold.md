# Credit rule sensitivity

The research rule holds SPY unless DBC leads the 126-session ranking,
SPY is at or below a return threshold and HYG has kept pace with IEI
over five sessions. A switch at the next open locks DBC for 21 sessions.
The registered threshold is zero. This analysis leaves it unchanged.

Cumulative excess over SPY in percentage points. Each cell lists
10 and 30 basis points per fill respectively, including final exits.

| SPY threshold | Jan 2008 to Dec 2016 | Jan 2017 to Dec 18, 2026 |
| --- | ---: | ---: |
| -1% | +16.78 / +10.41 | +17.71 / +0.80 |
| -0.5% | +16.78 / +10.41 | +101.90 / +73.82 |
| 0% | +16.78 / +10.41 | +101.90 / +73.82 |
| +0.5% | +16.78 / +10.41 | +95.18 / +67.52 |
| +1% | +16.78 / +10.41 | +71.51 / +45.32 |

All five early entries or renewals occurred in 2008. Six of eight later
ones occurred in 2022. Suppressing new DBC starts in those respective
years produces zero in the first period and -17.21 / -21.39 in the second.
Delaying all signals one session instead gives +20.61 / +14.11 and
+57.24 / +31.93. These retrospective checks share observations. The
samples use different providers and the final hold can be truncated.

## December 28 reading

SPY gained 0.247% over 126 sessions and HYG relative to IEI gained 0.417%
over five sessions. A fresh decision would pick SPY at zero and DBC at
+0.5%. The existing research position remains DBC under the holding rule.
Through five of 63 sessions the simulated challenger returned -1.39%
versus +0.79% for SPY at 10 basis points per fill, including modeled
liquidation. This is separate from the paper account. Two daily inputs
arrived late, neither on a required decision date.

Run python -m analysis.credit_threshold with the local historical archives.
The current reading follows the latest available forward record.
