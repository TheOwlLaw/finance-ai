# Premarket weakness over the 21-session forecast horizon

Of 227 eligible starts from January 5 through November 27, 2026, six lacked a synchronized minute pair. The 63 starts where QQQ trailed SPY by at least 0.18 percentage points at 07:35 Eastern looked weaker in aggregate. Comparing starts within each month reversed that impression.

| Entry | Wins vs SPY | Mean gap | Median gap | Wins in 10 disjoint periods | Range of disjoint means |
| --- | ---: | ---: | ---: | ---: | ---: |
| Session open | 30/63 | -0.351 pp | -0.491 pp | 4 to 7 | -0.024 to +1.549 pp |
| 09:35 Eastern | 29/63 | -0.334 pp | -0.420 pp | 4 to 7 | +0.022 to +1.600 pp |

For each entry month, subtract the average QQQ minus SPY outcome on other observed dates from the average on weak mornings. Weight the 11 monthly differences equally. Weak mornings led by 0.214 points at the open and 0.198 points at 09:35. Eight and seven months respectively had positive differences. This sensitivity check changes both the comparison group and the weighting. It cannot isolate a causal effect.

The [one-day study](qqq_early.md) defines the premarket measure. The threshold was chosen after seeing the December 29 quote. Measure adjusted returns through the 21st session close after 0.10% per fill. Historical minutes are trade prices and may differ from executable quotes. Across all 221 usable dates QQQ beat SPY on 113 starts at each entry time.

The ranges consider all maximum-size sets of nonoverlapping weak periods. The endpoints can come from different sets. They are not confidence intervals. The overlapping samples and sensitivity to date selection give little reason to revise the recorded QQQ call.

Run python -m analysis.qqq_early_horizon using the saved minute and daily histories.
