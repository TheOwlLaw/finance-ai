# Can premarket commodity strength predict the regular session?

Run python -m analysis.dbc_premarket on the saved adjusted SIP minute
bars from the overnight study. Compare DBC and SPY returns from the
previous session's final minute close to the latest common minute close
from 09:00 through 09:09 Eastern. This allows time for delayed data.
Skip missing pairs. Measure DBC minus SPY from the 09:35 minute open
to the minute open ten minutes before close, before costs.

| Sample | Paired signals / possible | Scored positive / negative | Mean gap after positive / negative (pp) | Difference after dropping any one day (pp) |
|---|---:|---:|---:|---:|
| 11 DBC-selected periods | 76 / 220 | 39 / 36 | +0.197 / +0.105 | +0.025 to +0.162 |
| 12 quarterly periods in 2023-2025 | 48 / 240 | 23 / 22 | -0.477 / -0.139 | -0.569 to -0.173 |

One selected and three quarterly signals lacked a usable nonzero
signal and outcome pair. Median gaps also reverse ordering across
samples. A shared minute does not imply simultaneous trades or
executable quotes. Sparse coverage may systematically favor busy days.
The reversal survives any single deletion. Do not use this signal to
override the paper plan.
