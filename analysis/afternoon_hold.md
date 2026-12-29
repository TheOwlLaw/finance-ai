# Afternoon exposure and turnover

Replay with python -m analysis.afternoon_hold using 63 archived full
sessions from September 17 through December 16, 2026. Buy the sector
breadth pick at the 13:00 Eastern ask. Either sell at the 15:50 bid
and keep cash, hold until the pick changes at a later 13:00, or hold
SPY from 15:50 to the next 13:00. Liquidate at the last 15:50 bid.
Model proportional fees of 10 basis points per fill. No distributions,
interest, additional slippage or taxes. Assume no splits.

| Rule | Fills | Price return after fees | Gap vs holding SPY |
|---|---:|---:|---:|
| Daily | 126 | -13.09% | -4.25 pp |
| Daily SPY | 126 | -14.14% | -5.30 pp |
| Hold until change | 80 | -20.12% | -11.28 pp |
| SPY between | 250 | -28.28% | -19.44 pp |
| Hold SPY | 2 | -8.84% | 0.00 pp |
| Hold RSP | 2 | -2.46% | +6.38 pp |
| Hold QQQ | 2 | -10.88% | -2.04 pp |

The daily rule beat same-hours SPY by 1.05 points but lost to passive
SPY in each of three consecutive 21-session periods after fees. The
historical comparison is exploratory. The dashboard replays separate
forward registrations from December 29 through January 28 and withholds
the cumulative table if any due session lacks verified evidence.
No broker orders are submitted by this comparison.
