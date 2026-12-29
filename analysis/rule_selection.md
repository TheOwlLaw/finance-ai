# Selecting a rule from completed returns

Every 21 sessions, simulate holding SPY, holding QQQ and trading the frozen momentum rule over the prior 252 sessions. Start each candidate flat and sell at the last completed close. Choose the highest net result, breaking exact ties in the listed order. Trade its current target at the next open. Carry actual simulated holdings across decisions, paying only for trades. A fourth control repeats selection with only SPY and QQQ.

| Reference | Early median difference | Early wins | Recent median difference | Recent wins |
| --- | ---: | ---: | ---: | ---: |
| SPY | +41.82% | 20/21 | +28.69% | 19/21 |
| QQQ | -1.43% | 9/21 | -2.86% | 8/21 |
| Fixed momentum | +61.80% | 21/21 | +103.18% | 21/21 |
| Two-fund selector | +11.20% | 13/21 | +4.18% | 14/21 |

Differences are ratios of ending wealth minus one over complete 21-session blocks. Offset schedules overlap. The early evaluation begins in January 2008 and runs into 2016. The recent evaluation starts in July 2018 and runs into December 2026 for the earliest offset. Use 10 basis points per fill. Tripling costs lowers recent median relative wealth against SPY to +21.37% and against QQQ to -8.63%.

The December 28, 2026 close selects QQQ at either cost. The existing 21-session QQQ forecast covers this same choice. Count its realized outcome once. Reassessing the rule after that period requires fresh data.

This exploratory comparison follows inspection of both histories. Selection added little over passive QQQ and these results cannot establish an independent forecasting advantage. The paper trial retains its original rule. Reproduce with python -m analysis.rule_selection using the archived histories.
