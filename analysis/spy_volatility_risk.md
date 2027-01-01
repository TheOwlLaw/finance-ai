# Does recent volatility help the premarket forecast?

Use the same one-point event and historical blocks as [early SPY risk](spy_early_risk.md).
Classify volatility as high when the sample standard deviation of the
previous 20 open-to-close DBC minus SPY returns is at least one percentage
point. The joint model groups by both flags. Each group uses the same
20-observation shrinkage toward the pooled estimate. Only completed
earlier blocks contribute labels. Daily indicators can use earlier closes
within the current block. Scores below are mean squared probability
errors, with smaller values indicating better performance.

| Sample | Sessions | Pooled | Early SPY | Volatility | Joint |
|---|---:|---:|---:|---:|---:|
| DBC leader | 153 | .225992 | .227608 | .227296 | .226838 |
| Quarterly | 214 | .177519 | .169637 | .170073 | .166861 |
| Combined | 367 | .197727 | .193805 | .193929 | .191865 |
| Nov 30 through Dec 28, 2026 | 20 | .187534 | .189897 | .180329 | .183234 |

The last row is a separate chronological check fetched after fixing
the four models. Five events occurred. This short stretch has been
used in other research and cannot establish persistent improvement.
On December 28 the standard deviation was 0.775 points. The volatility
model using the original 424 historical observations estimated 19.40%.
Keep the original registered forecast unchanged. These estimates concern
magnitude only and cannot choose which asset to buy.

Run python -m analysis.spy_volatility_risk with local histories. The
first run fetches the last 21 daily sessions of adjusted minute bars
from Alpaca SIP, reserving one session for the prior close.

## Forward comparison from December 29 through January 28

Freeze the four models using the same 424 observations as the original
early SPY forecast. The four combinations of the two binary flags
determine the probabilities in analysis/relative_risk_forward.py.
Registration starts at 06:26 Eastern and ends strictly before the open.
Use only previous daily sessions and the fixed 06:00 to 06:09 SPY window.
Reuse the December 29 outcome from the original study. On later days use
the adjusted minute opens five minutes after opening and ten minutes
before closing. Missing inputs cannot substitute for low volatility.
An unregistered session is missed. A registered session without verified
prices stays pending. All four scores use exactly the same observations.

The primary comparison is the combined model against the pooled
historical probability by mean squared error. Report both individual
predictors alongside them. This small prospective sample does not
establish trading profitability. No signal here submits orders.
