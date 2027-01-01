# Opening paper execution review

On December 29, 2026, the first DBC and SPY paper buys produced a gap
of −0.06384 percentage points relative to hypothetical execution at
their respective pre-order IEX midpoints. This is a reference comparison,
not a measured transaction fee.

| Change in reference | Effect on DBC minus SPY (pp) |
|---|---:|
| IEX to consolidated SIP at the recorded quote time | −0.04349 |
| SIP from quote time to local submission claim | 0.00000 |
| SIP from claim to broker completion | −0.00338 |
| Broker fills relative to completion SIP midpoints | −0.01697 |
| Total | −0.06384 |

The first component explains about 68% of this midpoint comparison.
The latest SIP quotes strictly before the IEX timestamps were 5.9 ms
and 1.1 ms earlier, respectively. These are approximate time matches.
The consolidated midpoint stayed at 28.085 for DBC at all three
observations. SPY moved from 738.275 to 738.250 after the local claim.
No price path between samples or executable midpoint is assumed.

Run python -m analysis.opening_execution with the local paper ledger
and delayed SIP access. The review caches validated observations locally.
It holds actual quantities fixed, uses the initial budget per allocation
as denominator and reverses the sign for SPY. The claim time precedes
submission and may differ from broker receipt. Completion may cover more
than one fill. This one pair cannot establish recurring execution costs
or justify changes to the prediction rule.
