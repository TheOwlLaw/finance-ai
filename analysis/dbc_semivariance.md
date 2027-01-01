# Does downside volatility warn against DBC?

On December 28, 2026 the balance was -0.361. Down moves accounted for 68% of squared daily log changes in DBC divided by SPY over the previous 21 sessions. This exploratory rule would switch to SPY when down moves contribute more than half.

| Entry period | Cases | Switches | Correct calls | Always DBC wins | Mean gain vs keeping DBC (pp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2006-2016 | 17 | 7 | 8 | 11 | -0.241 |
| 2017-2026 | 29 | 12 | 14 | 16 | -0.425 |
| 2023 onward, subset | 7 | 3 | 4 | 3 | +0.104 |

The recent subset lost 0.850 points per case after removing its best switch. Keep the original DBC selection. The negative historical result does not validate reversing the rule.

Run `python -m analysis.dbc_semivariance` with the archived histories. Each separate vendor sample starts at the first eligible DBC leadership signal. Use only closes before entry and skip overlapping outcomes. Compare next open through the 21st close with 10 basis points per side on each fund. This tests a single holding period conditional on leadership. It excludes actual entry timing and portfolio transitions. Many signals have been explored on these histories, so these results need independent verification.
