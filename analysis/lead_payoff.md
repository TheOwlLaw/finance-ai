# Can the margin predict the size of future returns?

Keep this filter out of paper execution. Its December 28 estimate for DBC was −0.042 percentage points versus SPY, small compared with its historical DBC forecast error of 7.268 points.

Use the [same observations](lead_probability.md) to predict the signed 21-session difference in returns after 10 basis points per fill. Fit a linear regression for each of the 21 starting offsets in 2006–2016, with the lead scaled in tens of percentage points, a free intercept and unit ridge penalty on the slope. For each new decision use the median of all 21 predictions. One comparator takes the median of the training means. Another always predicts zero excess return.

| Entry cohort | Lead model | Training means | Zero | Schedules beating zero |
|---|---:|---:|---:|---:|
| 2017–2022 | 5.4500 | 5.4506 | 5.4186 | 9/21 |
| 2023–Dec 2026 | 5.1583 | 5.2023 | 5.1964 | 14/21 |
| Combined | 5.4007 | 5.3934 | 5.3882 | 9/21 |
| DBC selections | 7.2678 | 7.2972 | 7.3023 | 14/21 |

Entries are grouped by their start dates. Values are median root mean squared errors in percentage points. Each offset uses nonoverlapping holds, but dates overlap between offsets.

## Portfolio consequences

Replace a non-SPY fund with SPY when predicted excess return is zero or negative. Preserve cash decisions. Run each period independently from the next open in complete 21-session rotations. Charge only for fills, including terminal liquidation. Compare compounded cumulative returns across the same schedules.

| Period | Cost per fill | Median vs original (pp) | Median vs holding SPY (pp) | Improved vs original |
|---|---:|---:|---:|---:|
| 2017–2022 | 10 bp | −5.34 | −64.34 | 7/21 |
| 2023–Dec 2026 | 10 bp | −10.75 | −5.25 | 8/21 |
| Combined | 10 bp | −22.88 | −145.27 | 3/21 |
| Combined | 30 bp | −26.21 | −180.08 | 2/21 |

The small improvement in DBC forecast error did not establish a better portfolio rule. The later period has informed other experiments and is not an untouched validation sample. Run python -m analysis.lead_payoff using the local archives.
