# Does the winner survive unusually wide daily return spreads?

The December 28, 2026 close still selects DBC when all eight funds omit November 23, November 5 and November 4 from their momentum scores. This checks sensitivity to common dates without selecting dates based on which fund won.

For each prior 126-session window, rank dates by the difference between the highest and lowest daily log return. Drop the three widest spreads from every score, breaking date ties chronologically. Buy the highest positive remaining score at the next open or stay in cash. Include every day in realized returns. Rebalance every 21 sessions, charge both sides on changes and liquidate at the last close. The two adjusted price histories warm up separately.

Median cumulative differences in percentage points across 21 overlapping starting offsets follow. Positive drawdown differences mean smaller losses than the original rule. Wins count offsets that beat the original rule.

| Sample | Cost per fill (bp) | vs original | vs SPY | Drawdown difference | Wins |
|---|---:|---:|---:|---:|---:|
| Aug 2006 to Dec 2016 | 10 | -21.87 | +1.18 | -3.54 | 9 |
| Aug 2006 to Dec 2016 | 30 | -17.69 | -32.19 | -4.08 | 9 |
| Jul 2017 to Dec 2022 | 10 | +39.14 | -21.81 | +5.77 | 19 |
| Jul 2017 to Dec 2022 | 30 | +39.59 | -30.78 | +6.88 | 19 |
| Jan 2023 to Dec 28, 2026 | 10 | +8.63 | +18.94 | +4.21 | 14 |
| Jan 2023 to Dec 28, 2026 | 30 | +12.50 | +7.42 | +4.49 | 14 |

The recent advantage does not persist across older periods. These histories have informed multiple experiments and the offsets share returns. Treat this as an exploratory sensitivity check. Keep the paper strategy unchanged.

Reproduce with `python -m analysis.leader_rerank` using the project histories.
