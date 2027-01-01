# Using early SPY weakness to rotate into DBC

Compare the previous final regular minute close with the latest SPY
minute close from 06:00 through 06:09 Eastern. Hold DBC on weakness
and SPY on strength. Test the inverse separately. An absent or unchanged
price carries the prior holding, initially SPY. A second version ignores
moves smaller than 0.5% in either direction. This extra check was added
after observing turnover in the first replay.

Use 20 sessions per block after reserving one for the prior close.
Use adjusted SIP minute opens at 09:35 Eastern and ten minutes before
the final close, allowing up to four minutes for a common print.
Trade only on position changes. Apply 10 bp per purchase and sale,
including benchmark entry and final liquidation. These prices exclude
explicit spreads and do not guarantee fills.

Mean return differences versus holding SPY in percentage points.

| Sample | Weakness before costs | Weakness after costs | Large weakness after costs | Inverse after costs | Large inverse after costs |
|---|---:|---:|---:|---:|---:|
| 11 DBC leader periods | +1.852 | +0.096 | +0.284 | -3.753 | -2.077 |
| 12 quarterly periods | -0.582 | -2.422 | -1.402 | -3.028 | -1.691 |
| Nov 30 to Dec 28, 2026 | -5.031 | -6.732 | -1.744 | -0.433 | -3.711 |

The threshold reduced average purchases from 9.6 to 3.2 in leader
periods and 10.2 to 3.2 in quarterly periods. The filtered weakness
rule beat SPY in only four leader and two quarterly periods. These
archives have been explored repeatedly. Keep both rules out of execution.
Run python -m analysis.spy_early_direction with the saved minute histories.
