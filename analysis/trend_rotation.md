# Should rotation wait for a weak SPY trend?

Keep this rule out of paper trading. The December 28 close was 0.727% above the 200-session average, so the rule would have selected SPY instead of DBC. We tested it after observing weakness in DBC on December 29. That day is excluded from all results.

Every 21 sessions, hold SPY if its latest completed close exceeds its 200-session mean. Otherwise follow the existing 126-session rotation. Switch at the next adjusted open. Pay costs on actual position changes and final liquidation. Report only full holding periods.

| Sample | Beat SPY at 10 bps | Beat SPY at 30 bps | Trend drawdown | Rotation drawdown | SPY drawdown |
|---|---:|---:|---:|---:|---:|
| Nov 2006 to Dec 2015 | 16/21 | 13/21 | -30.49% | -30.49% | -55.19% |
| Oct 2016 to Dec 2021 | 0/21 | 0/21 | -33.80% | -36.91% | -33.80% |
| Jan 2022 to Dec 2026 | 9/21 | 6/21 | -27.23% | -28.80% | -22.09% |
| Oct 2016 to Dec 2026 | 1/21 | 0/21 | -33.80% | -36.91% | -33.80% |

Drawdowns are median peak-to-trough declines across 21 staggered schedules at 10 basis points per fill, using daily closing marks and final liquidation. Schedules overlap. The earlier sample uses archived Yahoo Finance adjusted prices. The later sample uses Alpaca adjusted SIP prices. The combined later row restarts neither wealth nor the schedule in January 2022.

Run python -m analysis.trend_rotation using the early-cycle and commodity breadth archives.
